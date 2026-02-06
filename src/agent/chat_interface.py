"""
Interactive chat interface for PIM monitoring agent.

Provides conversational interface for querying PIM activations and
user activities using natural language. Supports both AI Foundry agent
framework and direct query execution for backward compatibility.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict

from config.settings import Settings
from config.auth import AzureAuthenticator
from query.generator import QueryGenerator
from query.executor import QueryExecutor
from scanner.pim_detector import PIMDetector, PIMActivation
from correlator.activity_tracker import ActivityTracker
from report.formatter import ReportFormatter


logger = logging.getLogger(__name__)


class ChatInterface:
    """Interactive chat interface for PIM monitoring."""
    
    def __init__(self, settings: Settings):
        """
        Initialize chat interface.
        
        Args:
            settings: Application settings
        """
        self.settings = settings
        self.auth = AzureAuthenticator(settings)
        
        # Session state
        self.activations: List[PIMActivation] = []
        self.current_user: Optional[str] = None
        self.conversation_history: List[Dict[str, str]] = []
        
        # Components (initialized on first use)
        self._query_gen: Optional[QueryGenerator] = None
        self._executor: Optional[QueryExecutor] = None
        self._pim_detector: Optional[PIMDetector] = None
        self._activity_tracker: Optional[ActivityTracker] = None
        self._formatter: Optional[ReportFormatter] = None
        self._foundry_agent = None
        
        # Check if AI Foundry is configured
        self.use_foundry = self._check_foundry_config()
        if self.use_foundry:
            logger.info("AI Foundry configuration detected - using agent framework")
        else:
            logger.info("No AI Foundry configuration - using direct query execution")
    
    def _check_foundry_config(self) -> bool:
        """Check if AI Foundry is configured."""
        return all([
            self.settings.azure_ai_project_name,
            self.settings.azure_subscription_id,
            self.settings.azure_resource_group
        ])
    
    @property
    def query_generator(self) -> QueryGenerator:
        """Lazy initialization of query generator."""
        if self._query_gen is None:
            self._query_gen = QueryGenerator(
                self.auth.openai_client,
                self.settings.azure_openai_deployment
            )
        return self._query_gen
    
    @property
    def executor(self) -> QueryExecutor:
        """Lazy initialization of query executor."""
        if self._executor is None:
            self._executor = QueryExecutor(
                self.auth.logs_client,
                self.query_generator,
                self.settings.log_analytics_workspace_id
            )
        return self._executor
    
    @property
    def pim_detector(self) -> PIMDetector:
        """Lazy initialization of PIM detector."""
        if self._pim_detector is None:
            self._pim_detector = PIMDetector(self.executor)
        return self._pim_detector
    
    @property
    def activity_tracker(self) -> ActivityTracker:
        """Lazy initialization of activity tracker."""
        if self._activity_tracker is None:
            self._activity_tracker = ActivityTracker(self.executor)
        return self._activity_tracker
    
    @property
    def formatter(self) -> ReportFormatter:
        """Lazy initialization of formatter."""
        if self._formatter is None:
            self._formatter = ReportFormatter()
        return self._formatter
    
    @property
    def foundry_agent(self):
        """Lazy initialization of Foundry agent."""
        if self._foundry_agent is None and self.use_foundry:
            from agent.foundry_agent import FoundryAgent
            from tools.tool_handlers import ToolHandlers
            
            # Create tool handlers
            tool_handlers = ToolHandlers(
                pim_detector=self.pim_detector,
                activity_tracker=self.activity_tracker,
                query_executor=self.executor
            )
            
            # Create Foundry agent
            self._foundry_agent = FoundryAgent(
                settings=self.settings,
                tool_handlers=tool_handlers,
                credential=self.auth.credential
            )
            logger.info("Foundry agent initialized successfully")
        return self._foundry_agent
    
    def run(self) -> None:
        """
        Run interactive chat loop.
        
        Handles user input and routes to appropriate handlers.
        """
        logger.info("Starting interactive chat mode")
        
        # Print welcome banner
        self._print_welcome()
        
        # Validate connectivity
        try:
            print("Validating Azure connectivity...")
            self.auth.validate_connectivity()
            print("✓ Connected to Azure services\n")
        except Exception as e:
            print(f"❌ Failed to connect to Azure: {e}")
            print("Please check your configuration and try again.\n")
            return
        
        # Main chat loop
        while True:
            try:
                user_input = input("\n> ").strip()
                
                if not user_input:
                    continue
                
                # Handle special commands
                if user_input.lower() in ["exit", "quit", "q"]:
                    print("\n👋 Goodbye!\n")
                    break
                
                if user_input.lower() == "scan":
                    self._handle_scan()
                    continue
                
                if user_input.lower() in ["help", "?"]:
                    self._print_help()
                    continue
                
                if user_input.lower() in ["history", "context"]:
                    self._show_conversation_history()
                    continue
                
                # Handle natural language queries
                self._handle_query(user_input)
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!\n")
                break
            
            except Exception as e:
                logger.exception("Error handling user input")
                print(f"\n❌ Error: {e}\n")
    
    def _print_welcome(self) -> None:
        """Print welcome banner."""
        print("=" * 80)
        mode_str = "AI Foundry Agent" if self.use_foundry else "Direct Query Mode"
        print(f"🤖  Azure PIM Activity Audit Agent - {mode_str}")
        print("=" * 80)
        print()
        print("Commands:")
        print("  scan     - Scan for PIM activations in last 14 days")
        print("  history  - Show conversation context")
        print("  help     - Show this help message")
        print("  exit     - Exit the agent")
        print()
        print("You can also ask questions in natural language, such as:")
        print("  - What did john.doe@contoso.com do?")
        print("  - Show me failed operations in the last hour")
        print("  - What did they do? (referring to last mentioned user)")
        print()
    
    def _print_help(self) -> None:
        """Print help message."""
        print("\n📖 Help")
        print("\nAvailable Commands:")
        print("  scan     - Scan for PIM activations (last 14 days)")
        print("  history  - Show recent conversation context")
        print("  help     - Show this help")
        print("  exit     - Exit the agent")
        print("\nNatural Language Queries:")
        print("  You can ask questions about PIM activations and user activities.")
        print("  The agent will generate and execute appropriate queries.")
        print("  The agent remembers your conversation and time ranges!")
        print("\nExamples:")
        print("  > scan")
        print("  > Show me PIM activations in the last 10 days")
        print("  > What did user@domain.com do?")
        print("  > Show all failed operations  (will use the time range from previous query)")
        print("  > What did they do? (after mentioning a user)")
    
    def _handle_scan(self) -> None:
        """Handle the 'scan' command."""
        print("\n📊 Scanning for PIM activations (last 14 days)...\n")
        
        try:
            self.activations = self.pim_detector.scan_activations(lookback_hours=336)  # 14 days
            
            if not self.activations:
                print("✓ No PIM activations found in the last 24 hours.")
                return
            
            print(f"✅ Found {len(self.activations)} PIM elevation(s)\n")
            
            # Show clean activation details
            for i, activation in enumerate(self.activations, 1):
                # Who activated
                print(f"{i}. 👤 Who: {activation.user_principal}")
                
                # Who authorized
                if activation.is_self_authorized:
                    print(f"   🔐 Authorized by: Self (self-service activation)")
                else:
                    print(f"   🔐 Authorized by: {activation.requestor}")
                
                # Time window
                start = activation.activation_time.strftime('%Y-%m-%d %H:%M:%S')
                end = activation.expiration_time.strftime('%Y-%m-%d %H:%M:%S')
                duration = activation.duration_hours()
                print(f"   ⏰ Time window: {start} → {end} UTC ({duration:.1f}h)")
                
                # Reason (if meaningful)
                if activation.reason and activation.reason.strip():
                    print(f"   📝 Reason: {activation.reason}")
                
                print()
            
            print("💡 To see what changes a user made during elevation:")
            print(f"   > What did {self.activations[0].user_principal} do?")
            
        except Exception as e:
            logger.exception("Failed to scan PIM activations")
            print(f"❌ Failed to scan: {e}")
    
    def _handle_query(self, query: str) -> None:
        """
        Handle natural language query.
        
        Routes to Foundry agent if configured, otherwise uses direct query execution.
        
        Args:
            query: User's natural language query
        """
        logger.info(f"Processing query: {query}")
        
        if self.use_foundry:
            # Use AI Foundry agent framework
            self._handle_query_with_foundry(query)
        else:
            # Use direct query execution (legacy mode)
            self._handle_query_direct(query)
    
    def _handle_query_with_foundry(self, query: str) -> None:
        """
        Handle query using AI Foundry agent framework.
        
        Args:
            query: User's natural language query
        """
        print("\n🤖 Processing with AI Foundry agent...\n")
        
        try:
            response = self.foundry_agent.send_message(query)
            print(response)
            
            # Store in conversation history
            self.conversation_history.append({
                "user": query,
                "result": response[:200] + "..." if len(response) > 200 else response
            })
            
            # Update activations from tool handlers if scan was performed
            tool_handlers = self.foundry_agent.tool_handlers
            if tool_handlers._recent_activations:
                self.activations = tool_handlers._recent_activations
            
        except Exception as e:
            logger.exception("Failed to process query with Foundry agent")
            print(f"❌ Failed to process query: {e}")
            self.conversation_history.append({
                "user": query,
                "result": f"Error: {str(e)}"
            })
    
    def _handle_query_direct(self, query: str) -> None:
        """
        Handle query using direct query execution (legacy mode).
        
        Args:
            query: User's natural language query
        """
        
        # Check if query is about a specific user
        user_email = self._extract_user_email(query)
        
        if user_email:
            self._handle_user_activity_query(user_email)
            return
        
        # Check for pronoun references
        if self._contains_pronoun(query) and self.current_user:
            self._handle_user_activity_query(self.current_user)
            return
        
        # Generic query - use AI to generate and execute
        print("\n🤔 Analyzing query...\n")
        
        try:
            # Add conversation context
            context = self._build_query_context()
            
            results = self.executor.execute_generated_query(
                task_description=query,
                context=context
            )
            
            if not results:
                print("No results found for your query.")
                # Still store in conversation history for context
                self.conversation_history.append({
                    "user": query,
                    "result": "No results found"
                })
                return
            
            # Format and display results
            self._display_query_results(results)
            
            # Store conversation in history
            result_summary = f"Found {len(results)} result(s)"
            if len(results) > 0:
                # Extract time range info if present
                first_result = results[0]
                if 'TimeGenerated' in first_result:
                    result_summary += f" (latest: {first_result['TimeGenerated']})"
            
            self.conversation_history.append({
                "user": query,
                "result": result_summary
            })
            
        except Exception as e:
            logger.exception("Failed to process query")
            print(f"❌ Failed to process query: {e}")
            # Store error in conversation history
            self.conversation_history.append({
                "user": query,
                "result": f"Error: {str(e)}"
            })
    
    def _handle_user_activity_query(self, user_email: str) -> None:
        """
        Handle query about specific user's activities.
        
        Args:
            user_email: User's email/UPN
        """
        print(f"\n🔎 Looking up activities for {user_email}...\n")
        
        self.current_user = user_email
        
        try:
            # Check if we have activation info for this user
            activation = self._find_activation_for_user(user_email)
            
            if activation:
                # Get activities during elevation window
                activities = self.activity_tracker.get_user_activities(activation)
            else:
                # No activation found, query last 24 hours
                logger.info(f"No activation found for {user_email}, querying last 24h")
                end_time = datetime.utcnow()
                start_time = end_time - timedelta(hours=24)
                activities = self.activity_tracker.get_activities_by_upn(
                    user_email,
                    start_time,
                    end_time
                )
            
            # Display activities in clean format
            if not activities:
                print(f"\n✅ No Azure changes detected for {user_email} during elevation period.")
                # Store in conversation history
                self.conversation_history.append({
                    "user": f"Query activities for {user_email}",
                    "result": "No activities found"
                })
            else:
                print(f"\n📋 Azure Changes by {user_email}:\n")
                print(f"Found {len(activities)} change(s):\n")
                
                for i, activity in enumerate(activities, 1):
                    # When
                    when = activity.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # What service (extract from resource provider)
                    service = activity.resource_provider.replace('Microsoft.', '') if activity.resource_provider != 'N/A' else 'Unknown'
                    
                    # How (operation)
                    operation = activity.operation
                    
                    # What resource (simplified)
                    resource = activity.resource_id.split('/')[-1] if activity.resource_id != 'N/A' else activity.resource_group
                    
                    # Status indicator
                    status_icon = "✅" if "success" in activity.status.lower() else "❌"
                    
                    print(f"{i}. {status_icon} {when} UTC")
                    print(f"   🔧 Service: {service}")
                    print(f"   📝 Action: {operation}")
                    print(f"   📦 Resource: {resource}")
                    if activity.resource_group != 'N/A':
                        print(f"   📂 Resource Group: {activity.resource_group}")
                    print()
                
                # Store in conversation history
                self.conversation_history.append({
                    "user": f"Query activities for {user_email}",
                    "result": f"Found {len(activities)} activities"
                })
            
        except Exception as e:
            logger.exception(f"Failed to get activities for {user_email}")
            print(f"❌ Failed to retrieve activities: {e}")
            # Store error in conversation history
            self.conversation_history.append({
                "user": f"Query activities for {user_email}",
                "result": f"Error: {str(e)}"
            })
    
    def _extract_user_email(self, text: str) -> Optional[str]:
        """
        Extract user email from text.
        
        Args:
            text: Text to search
            
        Returns:
            Email address if found, None otherwise
        """
        import re
        
        # Simple email regex
        pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        matches = re.findall(pattern, text)
        
        if matches:
            return matches[0]
        
        return None
    
    def _contains_pronoun(self, text: str) -> bool:
        """
        Check if text contains pronouns referring to current user.
        
        Args:
            text: Text to check
            
        Returns:
            True if pronouns are detected
        """
        pronouns = ["they", "them", "their", "the user", "this user"]
        text_lower = text.lower()
        
        return any(pronoun in text_lower for pronoun in pronouns)
    
    def _find_activation_for_user(self, user_email: str) -> Optional[PIMActivation]:
        """
        Find activation for a user.
        
        Args:
            user_email: User email to find
            
        Returns:
            PIMActivation if found, None otherwise
        """
        for activation in self.activations:
            if activation.user_principal.lower() == user_email.lower():
                return activation
        
        return None
    
    def _build_query_context(self) -> str:
        """
        Build context string for query generation.
        
        Returns:
            Context string with conversation history including time ranges
        """
        if not self.conversation_history:
            return ""
        
        context_parts = ["Recent conversation context (use this to maintain continuity):"]
        
        # Include last 5 exchanges for better context
        for i, exchange in enumerate(self.conversation_history[-5:], 1):
            context_parts.append(f"{i}. User asked: {exchange['user']}")
            context_parts.append(f"   Result: {exchange['result']}")
        
        # Add explicit instruction about time ranges
        context_parts.append("\nIMPORTANT: If the user mentioned a time range in previous queries (e.g., 'last 10 days'), continue using that same time range for subsequent queries unless they specify a different time range.")
        
        return "\n".join(context_parts)
    
    def _show_conversation_history(self) -> None:
        """Display conversation history to the user."""
        if not self.conversation_history:
            print("\n💭 No conversation history yet.")
            print("Start by asking a question or running 'scan'.\n")
            return
        
        print("\n📜 Conversation History:\n")
        for i, exchange in enumerate(self.conversation_history, 1):
            print(f"{i}. 👤 You: {exchange['user']}")
            print(f"   🤖 Result: {exchange['result']}")
            print()
        
        print(f"Total: {len(self.conversation_history)} conversation(s)\n")
        print("💡 The agent uses this history to maintain context across queries.")
        print("   For example, if you specify a time range, it will be remembered.\n")
    
    def _display_query_results(self, results: List[Dict]) -> None:
        """
        Display query results in a readable format.
        
        Args:
            results: List of result dictionaries
        """
        if not results:
            return
        
        print(f"Found {len(results)} result(s):\n")
        
        # Check if results look like Azure activities
        first_result = results[0]
        is_azure_activity = all(k in first_result for k in ['TimeGenerated', 'Caller', 'OperationNameValue'])
        
        if is_azure_activity:
            # Format as Azure activities
            for i, result in enumerate(results[:20], 1):
                when = result.get('TimeGenerated', 'Unknown')
                if isinstance(when, datetime):
                    when = when.strftime('%Y-%m-%d %H:%M:%S')
                
                service = result.get('ResourceProvider', 'Unknown').replace('Microsoft.', '')
                operation = result.get('OperationNameValue', 'Unknown')
                resource = result.get('ResourceId', 'N/A')
                if resource != 'N/A':
                    resource = resource.split('/')[-1]
                status = result.get('ActivityStatusValue', 'Unknown')
                status_icon = "✅" if "success" in str(status).lower() else "❌"
                
                print(f"{i}. {status_icon} {when} UTC")
                print(f"   🔧 Service: {service}")
                print(f"   📝 Action: {operation}")
                print(f"   📦 Resource: {resource}")
                print()
        else:
            # Generic table format for other queries
            # Clean up InitiatedBy fields to show only userPrincipalName
            cleaned_results = []
            for result in results[:20]:
                cleaned_result = {}
                for key, value in result.items():
                    # Handle InitiatedBy field - extract userPrincipalName
                    if key == 'InitiatedBy' and isinstance(value, dict):
                        user_info = value.get('user', {})
                        if isinstance(user_info, dict):
                            cleaned_result[key] = user_info.get('userPrincipalName', str(value))
                        else:
                            cleaned_result[key] = str(value)
                    else:
                        cleaned_result[key] = value
                cleaned_results.append(cleaned_result)
            
            headers = list(first_result.keys())
            rows = []
            for result in cleaned_results:
                row = [str(result.get(h, ""))[:50] for h in headers]  # Truncate long values
                rows.append(row)
            
            table = self.formatter.format_table(headers, rows)
            print(table)
        
        if len(results) > 20:
            print(f"\n... and {len(results) - 20} more result(s)")
            print("\n💡 To see raw JSON data, ask: 'show me the raw data'")
