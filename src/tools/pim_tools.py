"""
Tool definitions for Azure AI Foundry Agent.

Defines the tools that the agent can use to interact with Azure PIM and Log Analytics.
"""

from azure.ai.projects.models import FunctionTool


def scan_pim_activations_tool() -> FunctionTool:
    """
    Define PIM scan tool for agent.
    
    Returns:
        FunctionTool for scanning PIM activations
    """
    return FunctionTool(
        name="scan_pim_activations",
        description="Scan Azure Log Analytics for Privileged Identity Management (PIM) role activations within a specified time window. Returns list of users who activated elevated privileges, when they activated, and for how long.",
        parameters={
            "type": "object",
            "properties": {
                "lookback_hours": {
                    "type": "integer",
                    "description": "How many hours back to scan for PIM activations. Default is 24 hours (1 day). Common values: 24 (1 day), 168 (7 days), 336 (14 days).",
                    "default": 24,
                    "minimum": 1,
                    "maximum": 720
                }
            }
        }
    )


def get_user_activities_tool() -> FunctionTool:
    """
    Define activity tracking tool for agent.
    
    Returns:
        FunctionTool for getting user activities during PIM elevation
    """
    return FunctionTool(
        name="get_user_activities",
        description="Get all Azure resource management activities performed by a specific user during their PIM elevation period. Shows what resources they created, modified, or deleted while having elevated privileges.",
        parameters={
            "type": "object",
            "properties": {
                "user_email": {
                    "type": "string",
                    "description": "Email address (userPrincipalName) of the user to track activities for. Example: john.doe@contoso.com"
                },
                "correlation_id": {
                    "type": "string",
                    "description": "Optional PIM activation correlation ID to narrow down the specific elevation window. If not provided, will search recent activations for this user."
                }
            },
            "required": ["user_email"]
        }
    )


def query_log_analytics_tool() -> FunctionTool:
    """
    Define generic log analytics query tool for agent.
    
    Returns:
        FunctionTool for executing custom Log Analytics queries
    """
    return FunctionTool(
        name="query_log_analytics",
        description="Execute a custom query against Azure Log Analytics using natural language. The AI will generate an appropriate Kusto (KQL) query based on your description. Use this for ad-hoc queries not covered by other tools.",
        parameters={
            "type": "object",
            "properties": {
                "query_description": {
                    "type": "string",
                    "description": "Natural language description of what data you want to query. Examples: 'Show me failed login attempts in the last hour', 'Find all resource group deletions today', 'List virtual machines created this week'"
                },
                "time_range": {
                    "type": "string",
                    "description": "Optional time range for the query. Examples: 'last 24 hours', 'past 7 days', 'today'. If not specified, defaults to last 24 hours."
                }
            },
            "required": ["query_description"]
        }
    )
