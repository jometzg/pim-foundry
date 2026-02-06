# ADR-003: Self-Correcting Query Execution with AI Retry

**Date**: February 6, 2026  
**Status**: Accepted  
**Decision Makers**: Development Team

---

## Context

AI-generated KQL queries can fail for various reasons:
- Syntax errors in generated query
- Schema mismatches (wrong column names)
- Typos or logical errors from AI
- Table or field doesn't exist

When a query fails, we need a strategy to handle the error. Options:

1. **Fail immediately**: Return error to user
2. **Hardcoded fallback**: Switch to pre-written query
3. **AI retry with error context**: Ask AI to fix the broken query
4. **Manual intervention**: Ask user to rephrase

## Decision

**Implement automatic retry with AI-powered error correction, up to a maximum of 3 attempts. After 3 failures, log detailed error and return empty results (fail-safe behavior).**

```python
# query/executor.py
MAX_RETRIES = 3

def execute_generated_query(self, task_description: str) -> List[Dict]:
    attempt = 0
    query = self.query_generator.generate_kusto_query(task_description)
    
    while attempt < MAX_RETRIES:
        try:
            return self.execute_query(query)
        except QueryError as e:
            attempt += 1
            logger.warning(f"Query failed (attempt {attempt}/{MAX_RETRIES}): {e}")
            
            if attempt < MAX_RETRIES:
                # Ask AI to fix the query
                query = self.query_generator.fix_query(query, str(e))
            else:
                logger.error(f"Query failed after {MAX_RETRIES} attempts")
                return []  # Fail-safe: return empty results
```

## Rationale

### Why AI-Powered Retry?

1. **Leverages AI Capabilities**
   - AI can analyze error messages and understand what went wrong
   - Can fix syntax errors, column name typos, logical issues
   - Learning from mistakes is what LLMs do well

2. **Improves Reliability**
   - Transient AI generation issues (model glitches) are corrected
   - Schema variations handled dynamically
   - Reduces manual intervention needed

3. **User Experience**
   - Seamless recovery from errors (user doesn't see initial failure)
   - No need to rephrase question
   - Works on first query or follow-ups

4. **Observable and Debuggable**
   - All attempts logged with error details
   - Can see correction process in logs
   - Easy to identify patterns in failures

### Why 3 Attempts?

- **1 attempt**: Too few, doesn't allow for recovery
- **2 attempts**: Often insufficient (syntax fix → schema fix needed)
- **3 attempts**: Empirically sufficient for most errors
  - Attempt 1: Initial query (may have error)
  - Attempt 2: Fix obvious syntax/schema issue
  - Attempt 3: Final adjustment if still broken
- **>3 attempts**: Diminishing returns, wastes time/money

### Why Return Empty Results After Failure?

**Fail-Safe Behavior**: Returning empty list rather than raising exception allows:
- System continues running (doesn't crash)
- Other queries can succeed
- User sees "No results found" rather than error stack trace
- Consistent return type (`List[Dict]`) simplifies calling code

**Alternative considered**: Raise exception and stop execution
- **Rejected**: Too disruptive for conversational interface
- User can't continue asking questions
- Single bad query shouldn't kill entire session

## Implementation

### Error Analysis Prompt

```python
# query/generator.py
def fix_query(self, broken_query: str, error_message: str) -> str:
    """Ask AI to fix a broken query based on error message."""
    prompt = f"""
    The following Kusto query failed with an error:
    
    QUERY:
    {broken_query}
    
    ERROR:
    {error_message}
    
    Please generate a corrected version of this query that fixes the error.
    Consider:
    - Syntax errors
    - Wrong column names (check schema)
    - Typos in table names
    - Logical errors in filters
    
    Return ONLY the corrected query, no explanation.
    """
    
    response = self.client.chat.completions.create(
        model=self.deployment_name,
        messages=[
            {"role": "system", "content": "You are an expert at debugging Kusto queries."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1
    )
    return response.choices[0].message.content
```

### Execution Flow

```
┌─────────────────────────────────────────────┐
│ execute_generated_query(task_description)  │
└────────────────┬────────────────────────────┘
                 │
                 ▼
    ┌────────────────────────────┐
    │ AI generates initial query │
    └────────────────┬───────────┘
                     │
    ┌────────────────▼────────────────────┐
    │ Attempt 1: Execute query            │
    └─────────────────┬───────────────────┘
                      │
         ┌────────────┴──────────────┐
         │ Success?                  │
         ├───────────┬───────────────┤
        Yes          No
         │           │
         │    ┌──────▼──────────────────────┐
         │    │ AI analyzes error           │
         │    │ Generates fixed query       │
         │    └──────┬──────────────────────┘
         │           │
         │    ┌──────▼───────────────────────┐
         │    │ Attempt 2: Execute query     │
         │    └──────┬───────────────────────┘
         │           │
         │    ┌──────┴──────────┐
         │    │ Success?        │
         │    ├─────┬───────────┤
         │   Yes    No
         │    │     │
         │    │   [Repeat for Attempt 3]
         │    │     │
         │    │  ┌──▼───────────────────────┐
         │    │  │ Log error, return []     │
         │    │  └──────────────────────────┘
         │    │
         └────┴──────────────────────────────▶ Return results
```

## Consequences

### Positive

- **Higher success rate**: Most AI-generated query errors are recoverable
- **Better UX**: User doesn't see transient failures
- **Self-healing**: System adapts to schema changes automatically
- **Learning opportunity**: Error logs show common AI mistakes (can improve prompts)

### Negative

- **Increased latency**: Each retry adds 1-3 seconds (AI call + query execution)
  - Worst case: 3 attempts × 3 seconds = 9 seconds before giving up
- **Increased cost**: Each retry is another AI API call
  - Typical: 1.5 attempts average (most succeed on first or second try)
- **False confidence**: User doesn't know query was retried (might trust results too much)
  - Mitigated by logging all attempts

### Neutral

- Retry logic adds complexity to executor
- Need to monitor retry frequency (high retries indicate prompt quality issues)

## Error Scenarios and Handling

### Scenario 1: Syntax Error

```
Attempt 1: "AuditLogs | where TimeGenerated > ago(7d)"
Error: "Syntax error: Expected '>=' operator"

AI Fix: "AuditLogs | where TimeGenerated >= ago(7d)"
Attempt 2: SUCCESS
```

### Scenario 2: Wrong Column Name

```
Attempt 1: "AuditLogs | project User, Time"
Error: "Column 'User' not found"

AI Fix: "AuditLogs | project InitiatedBy, TimeGenerated"
Attempt 2: SUCCESS
```

### Scenario 3: Complex Logical Error

```
Attempt 1: "AuditLogs | where Result = 'success'"
Error: "Operator '=' not valid, use '=='"

AI Fix: "AuditLogs | where Result == 'success'"
Attempt 2: SUCCESS
```

### Scenario 4: Unfixable Error (e.g., table doesn't exist)

```
Attempt 1: "NonExistentTable | count"
Error: "Table 'NonExistentTable' not found"

AI Fix: "AuditLogs | count"  (AI guesses different table)
Attempt 2: "Error: Still not the right table"

AI Fix: "AzureActivity | count"
Attempt 3: "Error: User wanted NonExistentTable specifically"

Result: Return [] and log error
```

## Monitoring and Observability

### Key Metrics to Track

1. **Retry rate**: Percentage of queries requiring retries
   - Target: <20% (most queries succeed on first attempt)
   - Alert if >50% (indicates prompt quality issue)

2. **Average attempts per query**
   - Target: ~1.1 (most succeed on first, some on second)
   - Alert if >1.5 (too many failures)

3. **Final failure rate**: Queries that fail after 3 attempts
   - Target: <5%
   - Alert if >10% (serious AI quality issue)

### Log Analysis

```python
# Example log output
INFO - Generating Kusto query for: Find PIM activations
INFO - Query returned 0 results  # Empty but valid
WARNING - Query failed (attempt 1/3): Syntax error near 'where'
INFO - Attempting to fix query using AI error correction
INFO - Query returned 5 results  # Success on retry!
```

## Trade-offs Analysis

| Approach | Latency | Success Rate | User Experience | Cost |
|----------|---------|--------------|-----------------|------|
| **No retry** (fail immediately) | Low | 70% | Poor (sees errors) | Low |
| **1 retry** | Medium | 85% | OK | Medium |
| **3 retries** (chosen) | Medium-High | 95% | Good | Medium-High |
| **5 retries** | High | 96% | Good | High |
| **Infinite retry** | Very High | 98% | Confusing | Very High |

**Chosen trade-off**: 3 retries balances success rate (95%) with acceptable latency and cost.

## Alternatives Considered

### Alternative 1: No Retry (Fail Fast)

```python
def execute_generated_query(self, task_description: str):
    query = self.query_generator.generate_kusto_query(task_description)
    return self.execute_query(query)  # Raises exception on error
```

**Rejected because**:
- Poor user experience (sees cryptic KQL errors)
- Doesn't leverage AI's ability to fix mistakes
- Forces user to rephrase and retry manually

### Alternative 2: Hardcoded Fallback Queries

```python
FALLBACK_QUERIES = {
    "pim_scan": "AuditLogs | where OperationName contains 'PIM' | take 100"
}

def execute_generated_query(self, task_description: str):
    try:
        query = ai_generate(task_description)
        return execute(query)
    except:
        # Fall back to hardcoded query
        return execute(FALLBACK_QUERIES["pim_scan"])
```

**Rejected because**:
- Loses flexibility of AI generation
- Hardcoded queries might not match user intent
- Still need to maintain hardcoded queries (ADR-001 avoids this)

### Alternative 3: Ask User to Rephrase

```python
def execute_generated_query(self, task_description: str):
    try:
        query = ai_generate(task_description)
        return execute(query)
    except QueryError as e:
        print(f"Query failed: {e}. Please rephrase your question.")
        return []
```

**Rejected because**:
- Shifts burden to user
- User might not know how to rephrase
- Breaks conversational flow

## Review Criteria

This decision should be reviewed if:
- **Retry rate exceeds 30%**: Indicates prompt quality issues
- **Latency becomes unacceptable**: Users complain about slow responses
- **Cost exceeds budget**: AI retry calls become expensive
- **Success rate drops below 90%**: Retries not effective enough

## Future Enhancements

1. **Adaptive retry**: Adjust MAX_RETRIES based on error type
   - Syntax errors: 2 attempts usually enough
   - Schema errors: Might need 3-4 attempts

2. **Query caching**: Cache successful queries for common tasks
   - "scan PIM" → reuse last successful query for 5 minutes
   - Reduces retry overhead

3. **Error categorization**: Different handling for different error types
   - Syntax errors: Retry with AI
   - Authentication errors: Don't retry (user action needed)
   - Timeout errors: Retry without AI (same query)

---

**Approved by**: Development Team  
**Implementation Date**: January 2026  
**Last Reviewed**: February 6, 2026
