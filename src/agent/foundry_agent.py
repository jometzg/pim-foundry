"""
Azure AI Foundry Agent implementation.

Wraps the AIProjectClient and manages agent threads, tool execution,
and conversation management using Azure AI Foundry Agent Framework.
"""

import logging
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from config.settings import Settings
from tools.pim_tools import (
    scan_pim_activations_tool,
    get_user_activities_tool,
    query_log_analytics_tool
)
from tools.tool_handlers import ToolHandlers


logger = logging.getLogger(__name__)


@dataclass
class ConversationMessage:
    """Represents a message in the conversation history."""
    role: str  # "user" or "assistant"
    content: str
    timestamp: str


class FoundryAgent:
    """Azure AI Foundry Agent wrapper for PIM monitoring."""
    
    AGENT_NAME = "PIM Activity Auditor"
    AGENT_INSTRUCTIONS = """You are a specialized Azure monitoring agent focused on Privileged Identity Management (PIM) activity auditing.

Your purpose is to help users:
1. Scan for PIM activations in Azure Active Directory
2. Track user activities during elevated privilege periods
3. Query Azure Log Analytics for custom investigations

Key capabilities:
- scan_pim_activations: Find PIM role activations within specified time range (default 24 hours, max 720 hours)
- get_user_activities: Track Azure activities for a specific user during their PIM elevation window
- query_log_analytics: Execute custom queries against Azure Log Analytics workspace

When users ask about PIM activities, privileged access, or elevated roles:
1. Use scan_pim_activations to find recent activations
2. Present results clearly with user email, activation time, duration, and reason
3. If asked about specific user activities, use get_user_activities with the user's email
4. For custom queries beyond PIM, use query_log_analytics with a clear description

Always provide:
- Timestamps in UTC
- Clear explanations of findings
- Security-relevant context (e.g., self-authorized activations, unusual times)
- Actionable insights

If no results are found, suggest expanding the time range or checking the query parameters."""

    def __init__(
        self,
        settings: Settings,
        tool_handlers: ToolHandlers,
        credential: Optional[DefaultAzureCredential] = None
    ):
        """
        Initialize the Foundry agent.
        
        Args:
            settings: Application settings with AI Project configuration
            tool_handlers: Tool execution handlers
            credential: Azure credential (defaults to DefaultAzureCredential)
        """
        self.settings = settings
        self.tool_handlers = tool_handlers
        self.credential = credential or DefaultAzureCredential()
        
        # Build AI Project endpoint
        # Use direct endpoint if provided, otherwise construct from components
        if settings.azure_ai_project_endpoint:
            endpoint = settings.azure_ai_project_endpoint
        else:
            # Format: https://{resource}.services.ai.azure.com/api/projects/{project}
            endpoint = f"https://{settings.azure_resource_group}.services.ai.azure.com/api/projects/{settings.azure_ai_project_name}"
        
        logger.info(f"Connecting to Azure AI Project: {endpoint}")
        
        # Initialize AI Project client
        self.project_client = AIProjectClient(
            endpoint=endpoint,
            credential=self.credential
        )
        
        # Get OpenAI client with agents API
        self.openai_client = self.project_client.get_openai_client()
        
        # Initialize agent and tools
        self._agent = None
        self._agent_id: Optional[str] = None
        self._tools = [
            scan_pim_activations_tool(),
            get_user_activities_tool(),
            query_log_analytics_tool()
        ]
        
        # Thread management
        self._current_thread_id: Optional[str] = None
        
        logger.info(f"FoundryAgent initialized for project: {settings.azure_ai_project_name}")
    
    def _ensure_agent(self) -> str:
        """Ensure the agent is created and configured. Returns agent ID."""
        if self._agent_id is None:
            logger.info("Creating AI Foundry agent...")
            
            # Convert FunctionTool objects to OpenAI tool format
            tools_dict = []
            for tool in self._tools:
                tools_dict.append({
                    "type": "function",
                    "function": tool
                })
            
            self._agent = self.openai_client.beta.assistants.create(
                model=self.settings.azure_openai_deployment,
                name=self.AGENT_NAME,
                instructions=self.AGENT_INSTRUCTIONS,
                tools=tools_dict
            )
            self._agent_id = self._agent.id
            logger.info(f"Agent created: {self._agent_id}")
        return self._agent_id
    
    def _ensure_thread(self) -> str:
        """Ensure a conversation thread exists. Returns thread ID."""
        if self._current_thread_id is None:
            logger.info("Creating new conversation thread...")
            thread = self.openai_client.beta.threads.create()
            self._current_thread_id = thread.id
            logger.info(f"Thread created: {self._current_thread_id}")
        return self._current_thread_id
    
    def reset_conversation(self):
        """Reset the conversation by creating a new thread."""
        logger.info("Resetting conversation thread...")
        self._current_thread_id = None
        self._ensure_thread()
    
    def send_message(self, user_message: str) -> str:
        """
        Send a message to the agent and get the response.
        
        Args:
            user_message: User's message/query
            
        Returns:
            Agent's response text
        """
        agent_id = self._ensure_agent()
        thread_id = self._ensure_thread()
        
        logger.info(f"User message: {user_message}")
        
        # Add user message to thread
        self.openai_client.beta.threads.messages.create(
            thread_id=thread_id,
            role="user",
            content=user_message
        )
        
        # Create and run
        run = self.openai_client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=agent_id
        )
        
        # Wait for completion and handle tool calls
        import time
        while run.status in ["queued", "in_progress", "requires_action"]:
            if run.status == "requires_action":
                # Execute required tools
                tool_calls = run.required_action.submit_tool_outputs.tool_calls
                tool_outputs = []
                
                for tool_call in tool_calls:
                    output = self._execute_tool(tool_call)
                    tool_outputs.append({
                        "tool_call_id": tool_call.id,
                        "output": output
                    })
                
                # Submit tool outputs
                run = self.openai_client.beta.threads.runs.submit_tool_outputs(
                    thread_id=thread_id,
                    run_id=run.id,
                    tool_outputs=tool_outputs
                )
            
            # Wait and check status
            time.sleep(1)
            run = self.openai_client.beta.threads.runs.retrieve(
                thread_id=thread_id,
                run_id=run.id
            )
        
        # Handle run completion
        if run.status == "completed":
            # Get the latest assistant message
            messages = self.openai_client.beta.threads.messages.list(thread_id=thread_id)
            for message in messages.data:
                if message.role == "assistant":
                    # Return the first text content
                    for content in message.content:
                        if content.type == "text":
                            response_text = content.text.value
                            logger.info(f"Agent response: {response_text[:200]}...")
                            return response_text
            
            return "No response from agent."
        
        elif run.status == "failed":
            error_msg = f"Agent run failed: {run.last_error}"
            logger.error(error_msg)
            return f"Error: {error_msg}"
        
        else:
            logger.warning(f"Unexpected run status: {run.status}")
            return f"Unexpected status: {run.status}"
    
    def _execute_tool(self, tool_call: Any) -> str:
        """
        Execute a tool call and return the result.
        
        Args:
            tool_call: Tool call from the agent
            
        Returns:
            JSON string with tool execution result
        """
        tool_name = tool_call.function.name
        arguments = json.loads(tool_call.function.arguments)
        
        logger.info(f"Executing tool: {tool_name} with args: {arguments}")
        
        # Route to appropriate handler
        if tool_name == "scan_pim_activations":
            result = self.tool_handlers.handle_scan_pim_activations(
                lookback_hours=arguments.get("lookback_hours", 24)
            )
        elif tool_name == "get_user_activities":
            result = self.tool_handlers.handle_get_user_activities(
                user_email=arguments["user_email"],
                correlation_id=arguments.get("correlation_id")
            )
        elif tool_name == "query_log_analytics":
            result = self.tool_handlers.handle_query_log_analytics(
                query_description=arguments["query_description"],
                time_range=arguments.get("time_range")
            )
        else:
            logger.error(f"Unknown tool: {tool_name}")
            result = {"success": False, "error": f"Unknown tool: {tool_name}"}
        
        return json.dumps(result)
    
    def get_conversation_history(self) -> List[ConversationMessage]:
        """
        Get the conversation history from the current thread.
        
        Returns:
            List of conversation messages
        """
        if self._current_thread_id is None:
            return []
        
        messages = self.openai_client.beta.threads.messages.list(thread_id=self._current_thread_id)
        history = []
        
        for message in reversed(messages.data):
            for content in message.content:
                if content.type == "text":
                    history.append(ConversationMessage(
                        role=message.role,
                        content=content.text.value,
                        timestamp=str(message.created_at)
                    ))
        
        return history
    
    def cleanup(self):
        """Clean up resources (delete agent and thread)."""
        if self._current_thread_id:
            try:
                self.openai_client.beta.threads.delete(thread_id=self._current_thread_id)
                logger.info(f"Thread deleted: {self._current_thread_id}")
            except Exception as e:
                logger.warning(f"Failed to delete thread: {e}")
        
        if self._agent_id:
            try:
                self.openai_client.beta.assistants.delete(assistant_id=self._agent_id)
                logger.info(f"Agent deleted: {self._agent_id}")
            except Exception as e:
                logger.warning(f"Failed to delete agent: {e}")
