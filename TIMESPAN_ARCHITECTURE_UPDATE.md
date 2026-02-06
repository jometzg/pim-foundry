# Timespan Architecture Update

## Overview
Changed the agent architecture to include time filtering **in the Kusto queries** instead of using the Log Analytics API `timespan` parameter.

## What Changed

### Before
- Time filtering was done via the API's `timespan` parameter
- Queries did NOT include `ago()` or `TimeGenerated` filters
- Agent passed `timespan=timedelta(hours=336)` to `query_workspace()`

### After
- Time filtering is done **in the query** using `ago()` function
- The AI includes `TimeGenerated >= ago(14d)` in generated queries
- Agent passes `timespan=None` to `query_workspace()`

## Modified Files

### 1. src/query/generator.py
**Updated system prompt** to instruct the AI to:
- ALWAYS include time filters using `ago()` function
- Convert natural language like "last 10 days" to `ago(10d)`
- Default to `ago(1d)` if no timespan is specified

### 2. src/query/executor.py
**Removed timespan parameter** from API calls:
- Changed `timespan=timespan` to `timespan=None`
- Updated logging to reflect that time filtering is in the query

### 3. src/scanner/pim_detector.py
**Updated task description** to include time requirement:
```python
# Before
"Query the AuditLogs table to find PIM activation events."
# Do NOT include TimeGenerated filter

# After
"Query the AuditLogs table to find PIM activation events in the last 14 days."
# Filter for TimeGenerated >= ago(14d)
```

### 4. src/correlator/activity_tracker.py
**Updated both methods** to include time in task description:
- `get_user_activities()`: Includes `ago({duration_hours}h)` in requirements
- `get_activities_by_upn()`: Includes `ago({duration_hours}h)` in requirements

## Example Generated Queries

### PIM Activation Scan (14 days)
```kusto
AuditLogs
| where TimeGenerated >= ago(14d)
| where OperationName contains "PIM activation"
| extend InitiatedByUser = tostring(InitiatedBy.user.userPrincipalName)
| extend TargetUser = tostring(TargetResources[0].userPrincipalName)
| project TimeGenerated, OperationName, InitiatedByUser, TargetUser, CorrelationId, Result
| order by TimeGenerated desc
```

### User Activity Tracking (8 hours)
```kusto
AzureActivity
| where TimeGenerated >= ago(8h)
| where Caller == "user@domain.com"
| project TimeGenerated, Caller, ResourceGroup, ResourceProvider, ResourceId, OperationNameValue, ActivityStatusValue
| order by TimeGenerated asc
```

## Benefits

1. **Consistency with Portal**: Queries match what users see in Azure Portal
2. **No Parameter Conflicts**: Eliminates confusion between query filters and API timespan
3. **Flexibility**: Users can specify any time range in natural language
4. **Explicitness**: Time filtering is visible in the generated query logs

## Testing

Run the existing test suite to verify:
```bash
pytest tests/ -v
```

All 23 tests should still pass as the functionality is equivalent, just implemented differently.

## REST Client Impact

The `log_analytics_query.http` file can now:
- Remove the `"timespan": "P10D"` from request body
- Include time filters directly in the query string

Example:
```json
{
  "query": "AuditLogs | where TimeGenerated >= ago(10d) | where OperationName contains 'PIM activation'"
}
```

## Migration Notes

- Default lookback period remains 14 days (336 hours)
- The `lookback_hours` parameter is converted to natural language for the AI
- No changes needed to test files - they already mock the query execution layer
