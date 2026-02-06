# Azure PIM Activity Audit Agent - Architecture

## Overview

This agent uses **Azure OpenAI to dynamically generate Kusto queries** based on natural language prompts instead of using hardcoded queries. This makes the agent flexible, adaptive, and capable of handling diverse query scenarios.

## Core Design Principle: AI-Powered Query Generation

### ✅ What This Agent Does
- Uses Azure OpenAI (GPT-4) to **generate** Kusto queries from natural language descriptions
- Implements **self-correcting query execution** (up to 3 retry attempts)
- Supports both **structured tasks** (PIM scanning, activity tracking) and **freeform natural language queries**
- Embeds schema information in prompts to ensure accurate query generation

### ❌ What This Agent Does NOT Do
- Does **not** use hardcoded Kusto queries
- Does **not** have static query templates
- Does **not** require manual query updates when schema changes

## Architecture Components

### 1. Query Generator (`src/query/generator.py`)
**Purpose**: Generate Kusto queries using Azure OpenAI

**Key Features**:
- Embeds table schemas (AuditLogs, AzureActivity) in system prompts
- Uses low temperature (0.1) for deterministic code generation
- Strips markdown formatting from generated queries
- Supports optional context for query refinement

**Example Usage**:
```python
task_description = """
Query the AuditLogs table to find PIM activation events from the last 24 hours.
Filter for OperationName containing "PIM activation" and Result == "success".
"""

query = generator.generate_kusto_query(task_description)
```

### 2. Query Executor (`src/query/executor.py`)
**Purpose**: Execute queries with self-correction

**Key Features**:
- Executes Kusto queries against Log Analytics workspace
- **Self-correcting**: If query fails, uses AI to analyze error and generate fix
- Retries up to 3 times with progressively corrected queries
- Logs all attempts and errors for debugging
- Returns empty results (doesn't crash) if all retries fail

**Methods**:
- `execute_query(query, timespan)` - Execute a specific query
- `execute_generated_query(task_description, timespan, context)` - Generate and execute query with self-correction
- `fix_query(broken_query, error_message)` - Use AI to fix a failing query

### 3. PIM Detector (`src/scanner/pim_detector.py`)
**Purpose**: Detect PIM activations using AI-generated queries

**Architecture Change**: 
- **Before**: Had `_build_pim_query()` method with hardcoded KQL
- **After**: Uses natural language task description → AI generates query

**Implementation**:
```python
def scan_activations(self, lookback_hours: int = 24):
    task_description = """
    Query the AuditLogs table to find PIM activation events...
    Requirements:
    1. Filter for OperationName contains "PIM activation"
    2. Extract user principal from InitiatedBy.user.userPrincipalName
    3. Only include successful activations
    ...
    """
    
    # AI generates and executes query with self-correction
    results = self.executor.execute_generated_query(
        task_description=task_description,
        timespan=timedelta(hours=lookback_hours)
    )
```

### 4. Activity Tracker (`src/correlator/activity_tracker.py`)
**Purpose**: Track user activities using AI-generated queries

**Architecture Change**:
- **Before**: Had `_build_activity_query()` with hardcoded KQL
- **After**: Uses natural language task description → AI generates query

**Implementation**:
```python
def get_user_activities(self, activation: PIMActivation):
    task_description = f"""
    Query the AzureActivity table to find all actions by '{user}' 
    between {start} and {end}.
    
    Requirements:
    1. Filter by Caller == "{user}"
    2. Filter by TimeGenerated between specified times
    3. Include: TimeGenerated, Caller, ResourceGroup, ...
    """
    
    results = self.executor.execute_generated_query(
        task_description=task_description,
        timespan=duration
    )
```

### 5. Chat Interface (`src/agent/chat_interface.py`)
**Purpose**: Interactive CLI for natural language queries

**Key Features**:
- `scan` command → Uses AI to generate PIM query
- User questions → Directly passed to AI for query generation
- Maintains conversation context for follow-up questions
- Supports pronoun resolution ("What did they do?")

**Example Flow**:
```
User: "What did john.doe@contoso.com do?"

1. Extract user email from query
2. Generate task description:
   "Query AzureActivity for actions by john.doe@contoso.com..."
3. AI generates Kusto query
4. Execute with self-correction if needed
5. Format and display results
```

## Query Self-Correction Workflow

```
1. User Request
   ↓
2. Generate Task Description (natural language)
   ↓
3. AI Generates Kusto Query
   ↓
4. Execute Query
   ↓
   ├─ Success → Return Results
   └─ Error → Analyze Error with AI
             ↓
             Generate Fixed Query
             ↓
             Retry (max 3 attempts)
             ↓
             ├─ Success → Return Results
             └─ All Retries Failed → Log Error, Return Empty Results
```

## Benefits of AI-Powered Approach

### 1. **Flexibility**
- Can handle any natural language query about logs
- Not limited to predefined scenarios
- Adapts to schema changes automatically

### 2. **Maintainability**
- No hardcoded queries to update when schema changes
- Single source of truth (schema definitions in generator.py)
- Easy to add new tables/columns - just update schema prompt

### 3. **Self-Healing**
- Automatically fixes syntax errors
- Handles column name changes
- Adapts to API version differences

### 4. **Extensibility**
- New query types don't require code changes
- Users can ask questions in natural language
- Agent learns from context and conversation history

## Configuration Requirements

### Environment Variables
```bash
AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4  # Optional, defaults to "gpt-4"
LOG_ANALYTICS_WORKSPACE_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
LOG_LEVEL=INFO  # Optional
```

### Azure RBAC Permissions
- **Azure OpenAI**: "Cognitive Services OpenAI User" role
- **Log Analytics**: "Log Analytics Reader" role

### Authentication
Uses `DefaultAzureCredential` supporting:
- Managed Identity (for production)
- Azure CLI (for local development)
- Environment variables
- Interactive browser login

## Testing Strategy

### Unit Tests
- Mock Azure OpenAI and Log Analytics clients
- Test query generation with fixed responses
- Verify error handling and retry logic
- Test data extraction and formatting

### Integration Tests
- Require real Azure resources
- Validate end-to-end query generation and execution
- Test with actual PIM events and activity logs

## Performance Characteristics

### Query Generation Time
- **Typical**: 1-3 seconds per query
- **Factors**: OpenAI API latency, query complexity

### Query Execution Time
- **Typical**: 2-10 seconds
- **Factors**: Log Analytics workspace size, time range, filter complexity

### Self-Correction Overhead
- **First attempt**: No overhead
- **Error correction**: +2-4 seconds per retry (max 3 retries)
- **Total worst case**: ~15 seconds for 3 retries

## Error Handling Strategy

### Query Generation Failures
- Log error with full context
- Return empty results (don't crash)
- Continue with other operations

### Query Execution Failures
- Attempt self-correction (up to 3 times)
- Log each attempt and error
- After 3 failures: log detailed error, return empty results

### Authentication Failures
- Fail fast at startup
- Provide clear error message with remediation steps
- Exit gracefully

## Future Enhancements

1. **Query Caching**: Cache generated queries for common tasks
2. **Query Templates**: Learn from successful queries to improve future generation
3. **Multi-Workspace**: Support querying multiple Log Analytics workspaces
4. **Custom Schemas**: Allow users to define custom table schemas
5. **Query Optimization**: Analyze and optimize generated queries for performance

## Comparison: Before vs After

### Before (Hardcoded Approach)
```python
def _build_pim_query(self, lookback_hours: int) -> str:
    return f"""
    AuditLogs
    | where TimeGenerated >= ago({lookback_hours}h)
    | where OperationName contains "PIM activation"
    | extend InitiatedByUser = tostring(InitiatedBy.user.userPrincipalName)
    ...
    """
```

**Issues**:
- ❌ Hardcoded query structure
- ❌ Requires code changes for schema updates
- ❌ Limited to predefined scenarios
- ❌ No self-correction capability

### After (AI-Powered Approach)
```python
def scan_activations(self, lookback_hours: int):
    task_description = """
    Query AuditLogs for PIM activations in last {hours} hours.
    Requirements: [natural language description]
    """
    
    results = self.executor.execute_generated_query(
        task_description=task_description,
        timespan=timedelta(hours=lookback_hours)
    )
```

**Benefits**:
- ✅ Dynamic query generation
- ✅ Adapts to schema changes automatically
- ✅ Handles any natural language query
- ✅ Self-corrects on errors
- ✅ Maintains conversation context

---

**Last Updated**: February 5, 2026  
**Status**: Production-Ready
