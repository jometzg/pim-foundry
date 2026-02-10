"""
Kusto query generator using Azure OpenAI.

Dynamically generates Kusto queries from natural language descriptions
with embedded schema information.
"""

import logging
from typing import Optional
from openai import AzureOpenAI


logger = logging.getLogger(__name__)


# Schema information for Log Analytics tables
AUDIT_LOGS_SCHEMA = """
AuditLogs table columns:
- TimeGenerated (datetime): Timestamp of the event
- OperationName (string): Name of the operation (e.g., "Add member to role completed (PIM activation)")
- InitiatedBy (dynamic): Nested JSON object with structure: { "user": { "userPrincipalName": "email@domain.com", "displayName": "User Name" } }
  To extract the email, use: tostring(InitiatedBy.user.userPrincipalName)
  To extract the display name, use: tostring(InitiatedBy.user.displayName)
- Reason for the activation, use the AdditionalDetails field with key "Justification"
- TargetResources (dynamic): JSON array with target resource details. Each element has "displayName" and "id" properties.
  To extract the first resource's display name, use: tostring(TargetResources[0].displayName)
- CorrelationId (string): Groups related PIM events (request/completion/expiration)
- ResultDescription (string): Reason for activation
- Result (string): Success, failure, or other status
- AdditionalDetails (dynamic): JSON array where first element may contain { "key": "isSelfAuthorized", "value": true/false }
  To extract self-authorization flag, use: tobool(AdditionalDetails[0].value)
"""

AZURE_ACTIVITY_SCHEMA = """
AzureActivity table columns:
- TimeGenerated (datetime): Timestamp of the activity
- Caller (string): Email/UPN of the user who performed the action
- ResourceGroup (string): Resource group name
- ResourceProvider (string): Azure resource provider
- ResourceId (string): Full Azure resource ID
- OperationNameValue (string): Operation performed
- ActivityStatusValue (string): Success, failure, or other status
- Properties (dynamic): Additional metadata as JSON
- SubscriptionId (string): Azure subscription ID
"""


class QueryGenerator:
    """Generates Kusto queries using Azure OpenAI."""
    
    def __init__(self, openai_client: AzureOpenAI, deployment_name: str):
        """
        Initialize query generator.
        
        Args:
            openai_client: Authenticated Azure OpenAI client
            deployment_name: Name of the OpenAI deployment to use
        """
        self.client = openai_client
        self.deployment_name = deployment_name
    
    def generate_kusto_query(
        self,
        task_description: str,
        context: Optional[str] = None
    ) -> str:
        """
        Generate a Kusto query from natural language description.
        
        Args:
            task_description: Natural language description of what to query
            context: Optional additional context (e.g., previous errors, conversation history)
            
        Returns:
            Executable Kusto query string
            
        Raises:
            Exception: If query generation fails
        """
        logger.info(f"Generating Kusto query for: {task_description}")
        
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(task_description, context)
        
        try:
            response = self.client.chat.completions.create(
                model=self.deployment_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,  # Low temperature for deterministic code generation
                max_tokens=1000
            )
            
            query = response.choices[0].message.content.strip()
            
            # Remove markdown code blocks if present
            query = self._clean_query(query)
            
            logger.debug(f"Generated query:\n{query}")
            return query
            
        except Exception as e:
            logger.error(f"Failed to generate query: {e}")
            raise Exception(f"Query generation failed: {e}")
    
    def fix_query(
        self,
        original_query: str,
        error_message: str,
        attempt_number: int
    ) -> str:
        """
        Generate a corrected version of a failed query.
        
        Args:
            original_query: The query that failed
            error_message: Error message from Kusto
            attempt_number: Which retry attempt this is (1-3)
            
        Returns:
            Corrected Kusto query
        """
        logger.info(f"Fixing query (attempt {attempt_number}/3)")
        
        fix_prompt = f"""
The following Kusto query produced an error:

```kusto
{original_query}
```

Error message:
{error_message}

Please analyze the error and provide a corrected version of the query.
Return ONLY the corrected Kusto query code without any explanation or markdown formatting.
"""
        
        try:
            response = self.client.chat.completions.create(
                model=self.deployment_name,
                messages=[
                    {"role": "system", "content": self._build_system_prompt()},
                    {"role": "user", "content": fix_prompt}
                ],
                temperature=0.1,
                max_tokens=1000
            )
            
            corrected_query = response.choices[0].message.content.strip()
            corrected_query = self._clean_query(corrected_query)
            
            logger.debug(f"Corrected query:\n{corrected_query}")
            return corrected_query
            
        except Exception as e:
            logger.error(f"Failed to fix query: {e}")
            raise Exception(f"Query fix failed: {e}")
    
    def _build_system_prompt(self) -> str:
        """Build system prompt with schema information."""
        return f"""You are an expert at writing Kusto (KQL) queries for Azure Log Analytics.

Your task is to generate executable Kusto queries based on user requirements.

Available table schemas:

{AUDIT_LOGS_SCHEMA}

{AZURE_ACTIVITY_SCHEMA}

Important guidelines:
1. Return ONLY executable Kusto query code
2. Do NOT wrap the query in markdown code blocks or formatting
3. Do NOT include explanations or comments
4. Use proper KQL syntax and operators
5. Handle JSON fields correctly using extend and parse operators
6. ALWAYS use 'ago()' function for time ranges (e.g., ago(1d), ago(10d), ago(24h))
7. If the user specifies a time range, include it in the query using ago()
8. If no timespan is specified in the task, default to ago(1d) for 1 day lookback
9. Use 'contains' for case-insensitive substring matching
10. Use 'project' to select specific columns
11. Use 'where' for filtering
12. Format datetime values properly

The query should be ready to execute as-is without any modifications."""
    
    def _build_user_prompt(
        self,
        task_description: str,
        context: Optional[str] = None
    ) -> str:
        """Build user prompt with task description and context."""
        prompt = f"Generate a Kusto query for the following task:\n\n{task_description}"
        
        if context:
            prompt += f"\n\nAdditional context:\n{context}"
        
        return prompt
    
    def _clean_query(self, query: str) -> str:
        """
        Clean query by removing markdown formatting.
        
        Args:
            query: Raw query string from OpenAI
            
        Returns:
            Cleaned query string
        """
        # Remove markdown code blocks
        if query.startswith("```"):
            lines = query.split("\n")
            # Remove first line if it's ```kusto or ```kql or ```
            if lines[0].strip().startswith("```"):
                lines = lines[1:]
            # Remove last line if it's ```
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            query = "\n".join(lines)
        
        return query.strip()
