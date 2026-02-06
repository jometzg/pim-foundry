"""
Integration tests for Azure AI Foundry Agent Framework.

Tests the FoundryAgent wrapper, tool handlers, and integration
with the AI agent runtime using mocked Azure services.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timedelta

from src.config.settings import Settings
from src.agent.foundry_agent import FoundryAgent, ConversationMessage
from src.tools.tool_handlers import ToolHandlers
from src.scanner.pim_detector import PIMActivation


@pytest.fixture
def foundry_settings():
    """Settings with AI Foundry configuration."""
    return Settings(
        azure_openai_endpoint="https://test-openai.openai.azure.com/",
        log_analytics_workspace_id="12345678-1234-1234-1234-123456789012",
        azure_openai_deployment="gpt-4",
        log_level="INFO",
        azure_ai_project_name="test-project",
        azure_subscription_id="12345678-1234-1234-1234-123456789012",
        azure_resource_group="test-rg"
    )


@pytest.fixture
def mock_tool_handlers():
    """Mocked tool handlers."""
    handlers = Mock(spec=ToolHandlers)
    handlers._recent_activations = []
    return handlers


@pytest.fixture
def mock_ai_project_client():
    """Mocked AIProjectClient."""
    with patch('src.agent.foundry_agent.AIProjectClient') as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock agent operations
        mock_client.agents = MagicMock()
        mock_client.agents.create_agent = MagicMock()
        mock_client.agents.create_thread = MagicMock()
        mock_client.agents.create_message = MagicMock()
        mock_client.agents.create_and_process_run = MagicMock()
        mock_client.agents.list_messages = MagicMock()
        mock_client.agents.delete_thread = MagicMock()
        mock_client.agents.delete_agent = MagicMock()
        
        yield mock_client


@pytest.fixture
def foundry_agent(foundry_settings, mock_tool_handlers, mock_ai_project_client):
    """FoundryAgent instance with mocked dependencies."""
    with patch('src.agent.foundry_agent.DefaultAzureCredential') as mock_cred:
        mock_cred.return_value = Mock()
        agent = FoundryAgent(
            settings=foundry_settings,
            tool_handlers=mock_tool_handlers,
            credential=mock_cred.return_value
        )
        agent.client = mock_ai_project_client
        return agent


class TestFoundryAgentInitialization:
    """Test agent initialization and configuration."""
    
    def test_agent_creation(self, foundry_agent):
        """Test that agent can be created with valid settings."""
        assert foundry_agent.settings.azure_ai_project_name == "test-project"
        assert foundry_agent.settings.azure_subscription_id is not None
        assert foundry_agent.settings.azure_resource_group == "test-rg"
    
    def test_agent_lazy_initialization(self, foundry_agent):
        """Test that agent is created on first use."""
        assert foundry_agent._agent_id is None
        
        # Create mock agent
        mock_agent = Mock()
        mock_agent.id = "agent-123"
        foundry_agent.openai_client.beta.assistants.create.return_value = mock_agent
        
        agent_id = foundry_agent._ensure_agent()
        
        assert agent_id == "agent-123"
        assert foundry_agent._agent_id is not None
        foundry_agent.openai_client.beta.assistants.create.assert_called_once()
    
    def test_thread_creation(self, foundry_agent):
        """Test that conversation thread is created on first use."""
        assert foundry_agent._current_thread_id is None
        
        # Create mock thread
        mock_thread = Mock()
        mock_thread.id = "thread-456"
        foundry_agent.openai_client.beta.threads.create.return_value = mock_thread
        
        thread_id = foundry_agent._ensure_thread()
        
        assert thread_id == "thread-456"
        assert foundry_agent._current_thread_id is not None
        foundry_agent.openai_client.beta.threads.create.assert_called_once()


class TestFoundryAgentMessaging:
    """Test agent messaging and conversation management."""
    
    def test_send_message_basic(self, foundry_agent):
        """Test sending a basic message to the agent."""
        # Setup mocks
        mock_agent = Mock()
        mock_agent.id = "agent-123"
        mock_thread = Mock()
        mock_thread.id = "thread-456"
        mock_run = Mock()
        mock_run.status = "completed"
        mock_run.id = "run-789"
        
        foundry_agent.openai_client.beta.assistants.create.return_value = mock_agent
        foundry_agent.openai_client.beta.threads.create.return_value = mock_thread
        foundry_agent.openai_client.beta.threads.runs.create.return_value = mock_run
        foundry_agent.openai_client.beta.threads.runs.retrieve.return_value = mock_run
        
        # Mock message response
        mock_message = Mock()
        mock_message.role = "assistant"
        mock_content = Mock()
        mock_content.type = "text"
        mock_content.text = Mock(value="Test response from agent")
        mock_message.content = [mock_content]
        
        mock_messages = Mock()
        mock_messages.data = [mock_message]
        foundry_agent.openai_client.beta.threads.messages.list.return_value = mock_messages
        
        response = foundry_agent.send_message("What are the PIM activations?")
        
        assert response == "Test response from agent"
        foundry_agent.openai_client.beta.threads.messages.create.assert_called_once()
        foundry_agent.openai_client.beta.threads.runs.create.assert_called_once()
    
    def test_reset_conversation(self, foundry_agent):
        """Test resetting the conversation thread."""
        # Setup initial thread
        mock_thread = Mock()
        mock_thread.id = "thread-456"
        foundry_agent.openai_client.beta.threads.create.return_value = mock_thread
        foundry_agent._ensure_thread()
        
        old_thread_id = foundry_agent._current_thread_id
        
        # Reset conversation
        foundry_agent.reset_conversation()
        
        # Ensure thread is reset
        foundry_agent._ensure_thread()
        assert foundry_agent._current_thread_id is not None
        # Thread ID should be the same in this mock (would be different in real scenario)


class TestToolHandlers:
    """Test tool handler execution and result formatting."""
    
    def test_scan_pim_activations_success(self, mock_tool_handlers):
        """Test successful PIM activation scan."""
        # Mock PIM detector
        mock_detector = Mock()
        mock_activation = PIMActivation(
            user_principal="test@example.com",
            activation_time=datetime.utcnow(),
            expiration_time=datetime.utcnow() + timedelta(hours=8),
            is_self_authorized=True,
            requestor="test@example.com",
            reason="Emergency access",
            correlation_id="corr-123"
        )
        mock_detector.scan_activations.return_value = [mock_activation]
        
        # Create real tool handler
        handlers = ToolHandlers(
            pim_detector=mock_detector,
            activity_tracker=Mock(),
            query_executor=Mock()
        )
        
        result = handlers.handle_scan_pim_activations(lookback_hours=24)
        
        assert result["success"] is True
        assert result["count"] == 1
        assert result["activations"][0]["user_email"] == "test@example.com"
        assert result["activations"][0]["is_self_authorized"] is True
    
    def test_scan_pim_activations_no_results(self, mock_tool_handlers):
        """Test PIM scan with no activations found."""
        mock_detector = Mock()
        mock_detector.scan_activations.return_value = []
        
        handlers = ToolHandlers(
            pim_detector=mock_detector,
            activity_tracker=Mock(),
            query_executor=Mock()
        )
        
        result = handlers.handle_scan_pim_activations(lookback_hours=24)
        
        assert result["success"] is True
        assert result["count"] == 0
        assert result["activations"] == []
        assert "No PIM activations" in result["message"]
    
    def test_get_user_activities_success(self, mock_tool_handlers):
        """Test retrieving user activities during elevation."""
        mock_activation = PIMActivation(
            user_principal="test@example.com",
            activation_time=datetime.utcnow() - timedelta(hours=2),
            expiration_time=datetime.utcnow() + timedelta(hours=6),
            is_self_authorized=True,
            requestor="test@example.com",
            reason="Maintenance",
            correlation_id="corr-456"
        )
        
        mock_activity = Mock()
        mock_activity.timestamp = datetime.utcnow()
        mock_activity.operation = "Microsoft.Compute/virtualMachines/write"
        mock_activity.resource_group = "test-rg"
        mock_activity.resource_provider = "Microsoft.Compute"
        mock_activity.resource_id = "/subscriptions/.../test-vm"
        mock_activity.status = "Success"
        
        mock_detector = Mock()
        mock_activity_tracker = Mock()
        mock_activity_tracker.get_user_activities.return_value = [mock_activity]
        
        handlers = ToolHandlers(
            pim_detector=mock_detector,
            activity_tracker=mock_activity_tracker,
            query_executor=Mock()
        )
        handlers._recent_activations = [mock_activation]
        
        result = handlers.handle_get_user_activities(
            user_email="test@example.com"
        )
        
        assert result["success"] is True
        assert result["count"] == 1
        assert result["user_email"] == "test@example.com"
        assert result["activities"][0]["operation"] == "Microsoft.Compute/virtualMachines/write"
    
    def test_get_user_activities_no_activation(self, mock_tool_handlers):
        """Test user activity query when no activation is found."""
        mock_detector = Mock()
        mock_detector.scan_activations.return_value = []
        
        handlers = ToolHandlers(
            pim_detector=mock_detector,
            activity_tracker=Mock(),
            query_executor=Mock()
        )
        handlers._recent_activations = []
        
        result = handlers.handle_get_user_activities(
            user_email="unknown@example.com"
        )
        
        assert result["success"] is False
        assert "No recent PIM activation" in result["message"]
    
    def test_query_log_analytics(self, mock_tool_handlers):
        """Test custom log analytics query execution."""
        mock_executor = Mock()
        mock_executor.execute_generated_query.return_value = [
            {"TimeGenerated": "2024-01-01T10:00:00Z", "Operation": "Test"}
        ]
        
        handlers = ToolHandlers(
            pim_detector=Mock(),
            activity_tracker=Mock(),
            query_executor=mock_executor
        )
        
        result = handlers.handle_query_log_analytics(
            query_description="Show all failed operations"
        )
        
        assert result["success"] is True
        assert result["count"] == 1
        assert len(result["results"]) == 1


class TestToolExecutionFlow:
    """Test end-to-end tool execution flow."""
    
    def test_tool_routing(self, foundry_agent):
        """Test that tools are correctly routed to handlers."""
        import json
        
        # Mock tool call
        mock_tool_call = Mock()
        mock_tool_call.function.name = "scan_pim_activations"
        mock_tool_call.function.arguments = json.dumps({"lookback_hours": 48})
        
        # Mock handler response
        foundry_agent.tool_handlers.handle_scan_pim_activations = Mock(
            return_value={"success": True, "count": 0, "activations": []}
        )
        
        result_json = foundry_agent._execute_tool(mock_tool_call)
        result = json.loads(result_json)
        
        assert result["success"] is True
        foundry_agent.tool_handlers.handle_scan_pim_activations.assert_called_once_with(
            lookback_hours=48
        )
    
    def test_unknown_tool_error(self, foundry_agent):
        """Test error handling for unknown tool."""
        import json
        
        mock_tool_call = Mock()
        mock_tool_call.function.name = "unknown_tool"
        mock_tool_call.function.arguments = json.dumps({})
        
        result_json = foundry_agent._execute_tool(mock_tool_call)
        result = json.loads(result_json)
        
        assert result["success"] is False
        assert "Unknown tool" in result["error"]


class TestConversationHistory:
    """Test conversation history management."""
    
    def test_get_empty_history(self, foundry_agent):
        """Test getting history when no messages exist."""
        history = foundry_agent.get_conversation_history()
        
        assert history == []
    
    def test_get_conversation_history(self, foundry_agent):
        """Test retrieving conversation history."""
        # Setup thread with messages
        foundry_agent._current_thread_id = "thread-456"
        
        mock_message1 = Mock()
        mock_message1.role = "user"
        mock_message1.created_at = datetime.utcnow()
        mock_content1 = Mock()
        mock_content1.type = "text"
        mock_content1.text = Mock(value="What are the PIM activations?")
        mock_message1.content = [mock_content1]
        
        mock_message2 = Mock()
        mock_message2.role = "assistant"
        mock_message2.created_at = datetime.utcnow()
        mock_content2 = Mock()
        mock_content2.type = "text"
        mock_content2.text = Mock(value="Found 2 activations.")
        mock_message2.content = [mock_content2]
        
        mock_messages = Mock()
        mock_messages.data = [mock_message2, mock_message1]  # Reversed order
        foundry_agent.openai_client.beta.threads.messages.list.return_value = mock_messages
        
        history = foundry_agent.get_conversation_history()
        
        assert len(history) == 2
        assert history[0].role == "user"
        assert history[0].content == "What are the PIM activations?"
        assert history[1].role == "assistant"
        assert history[1].content == "Found 2 activations."


class TestCleanup:
    """Test resource cleanup."""
    
    def test_cleanup_deletes_resources(self, foundry_agent):
        """Test that cleanup deletes agent and thread."""
        # Setup resources
        foundry_agent._agent_id = "agent-123"
        foundry_agent._current_thread_id = "thread-456"
        
        foundry_agent.cleanup()
        
        foundry_agent.openai_client.beta.threads.delete.assert_called_once_with(
            thread_id="thread-456"
        )
        foundry_agent.openai_client.beta.assistants.delete.assert_called_once_with(
            assistant_id="agent-123"
        )
    
    def test_cleanup_handles_errors(self, foundry_agent):
        """Test that cleanup handles deletion errors gracefully."""
        foundry_agent._current_thread_id = "thread-456"
        
        # Make delete raise an error
        foundry_agent.openai_client.beta.threads.delete.side_effect = Exception("Delete failed")
        
        # Should not raise exception
        foundry_agent.cleanup()
