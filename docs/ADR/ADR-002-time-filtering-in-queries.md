# ADR-002: Time Filtering in KQL Queries (Not API Parameters)

**Date**: February 6, 2026  
**Status**: Accepted  
**Decision Makers**: Development Team

---

## Context

Log Analytics queries can specify time filters in two ways:

1. **In the query itself** using KQL `ago()` function:
   ```kusto
   AuditLogs
   | where TimeGenerated >= ago(7d)
   ```

2. **Via API parameter** when calling `LogsQueryClient.query_workspace()`:
   ```python
   client.query_workspace(
       workspace_id=workspace_id,
       query="AuditLogs",
       timespan=timedelta(days=7)  # API-level filter
   )
   ```

Both approaches achieve the same result, but have different implications for our AI-generated query system.

## Decision

**All time filtering will be embedded in KQL queries using the `ago()` function. The API `timespan` parameter will ALWAYS be `None`.**

```python
# query/executor.py
def execute_query(self, query: str, timespan: Optional[timedelta] = None) -> List[Dict]:
    # ALWAYS pass timespan=None to API
    response = self.logs_client.query_workspace(
        workspace_id=self.workspace_id,
        query=query,
        timespan=None  # Time filter is IN the query
    )
```

## Rationale

### Reasons for In-Query Filtering

1. **Explicit and Auditable**
   - Time filter visible in logged query text
   - Easy to debug: see exactly what time range was queried
   - Query logs show complete picture (no hidden API parameters)

2. **AI Reasoning**
   - AI can see and reason about time ranges in task description
   - AI can adjust time filters during error correction
   - AI can maintain time context across conversation
   - Example: "Show me more" → AI knows to keep same time range

3. **Query Portability**
   - Generated queries can be copied and run in Azure Portal
   - No need to explain separate API parameters
   - Queries are self-contained and complete

4. **Consistency with Kusto Patterns**
   - Standard KQL practice uses `ago()` for relative time
   - Matches how queries are written manually
   - `ago()` is more idiomatic than absolute timestamps

5. **Conversation History**
   - User says "scan last 48 hours"
   - Follow-up: "what about last week?" → AI generates new `ago(7d)`
   - Time range is part of conversational context, not hidden parameter

### Why Not API Parameter?

Using `timespan` API parameter would:
- Hide time filter from query logs (not visible in KQL text)
- Require passing parameter separately through all layers
- Make AI-generated queries incomplete (need external parameter)
- Break query portability (can't copy-paste to Azure Portal)
- Add confusion: which filter takes precedence if both specified?

## Implementation

### Query Generator Prompt

```python
# query/generator.py
system_prompt = """
You are an expert Kusto query writer.

CRITICAL RULES:
1. ALWAYS include time filters using ago() function
2. NEVER use absolute timestamps
3. If user specifies time range, convert to ago() in query
4. Default to ago(1d) if no timespan specified

Examples:
- "last 24 hours" → where TimeGenerated >= ago(1d)
- "past week" → where TimeGenerated >= ago(7d)
- "last 2 hours" → where TimeGenerated >= ago(2h)
"""
```

### Executor Ignores Timespan

```python
# query/executor.py
def execute_query(self, query: str, timespan: Optional[timedelta] = None) -> List[Dict]:
    """
    Execute Kusto query against Log Analytics.
    
    Args:
        query: KQL query with time filters using ago()
        timespan: IGNORED - time filtering in query via ago() function
    
    Note: timespan parameter exists for compatibility but is always None.
          All time filtering MUST be in the query itself.
    """
    logger.info("Executing query with time filtering in query via ago() function")
    
    response = self.logs_client.query_workspace(
        workspace_id=self.workspace_id,
        query=query,
        timespan=None  # ALWAYS None
    )
```

## Consequences

### Positive

- Query logs show complete picture (time filters visible)
- AI can reason about and adjust time ranges
- Queries are portable (copy-paste to Azure Portal works)
- Consistent with standard KQL patterns
- Conversation context includes time ranges naturally

### Negative

- Cannot use Log Analytics API-level time optimization
  - API parameter might enable query plan optimization
  - Performance impact likely negligible for our use case
- Must trust AI to always include time filters
  - Mitigated by explicit prompt instructions
  - System prompt emphasizes ALWAYS use ago()

### Neutral

- Adds 10-20 characters to each query (`where TimeGenerated >= ago(7d)`)
- Minor token cost increase for AI (negligible)

## Examples

### Before (if using API parameter)

```python
# Query generation
query = "AuditLogs | where OperationName contains 'PIM'"  # No time filter

# Execution
results = executor.execute_query(query, timespan=timedelta(days=7))  # Hidden filter
```

**Problems**:
- Time filter not visible in query log
- Can't copy query to Azure Portal (missing time filter)
- AI can't see time range to adjust it

### After (current approach)

```python
# Query generation
task = "Query AuditLogs for PIM activations in last 7 days"
query = ai.generate(task)
# Result: "AuditLogs | where TimeGenerated >= ago(7d) | where OperationName contains 'PIM'"

# Execution
results = executor.execute_query(query, timespan=None)  # Time filter in query
```

**Benefits**:
- Time filter visible: `ago(7d)` in query text
- Can copy-paste to Azure Portal
- AI sees and can adjust time range
- Query log shows complete query

## Edge Cases

### No Time Filter Specified

If user doesn't specify time range:
```python
task = "Show me PIM activations"  # No time mentioned
```

AI prompt instructs to default to `ago(1d)`:
```kusto
AuditLogs
| where TimeGenerated >= ago(1d)  -- Default
| where OperationName contains "PIM"
```

### Absolute Timestamps

User might say "between 2PM and 4PM today":
```python
task = "PIM activations between 2PM and 4PM today"
```

AI converts to relative time:
```kusto
AuditLogs
| where TimeGenerated >= ago(10h)  -- If current time is midnight
| where TimeGenerated <= ago(8h)
```

Or uses `between()`:
```kusto
AuditLogs
| where TimeGenerated between(ago(10h) .. ago(8h))
```

## Related Decisions

- **ADR-001**: AI-generated queries (enables this decision)
- **ADR-003**: Query retry logic (AI can fix time filter syntax errors)

## Compliance

All existing code must follow this pattern:

**✅ Correct**:
```python
task = f"Query AuditLogs for events in last {days}d"
results = executor.execute_generated_query(task)
```

**❌ Incorrect**:
```python
task = "Query AuditLogs for events"  # No time filter
results = executor.execute_query(task, timespan=timedelta(days=7))
```

## Monitoring

To ensure compliance:
1. Log all queries at INFO level
2. Monitor for queries without `ago()` in text
3. Alert if `timespan != None` passed to API

## Review

This decision should be reviewed if:
- Log Analytics changes time filtering behavior
- Performance issues arise from not using API parameter
- AI frequently fails to include time filters
- New Azure Monitor API offers better time filtering

---

**Approved by**: Development Team  
**Implementation Date**: January 2026  
**Last Reviewed**: February 6, 2026  
**Related Documentation**: `TIMESPAN_ARCHITECTURE_UPDATE.md`
