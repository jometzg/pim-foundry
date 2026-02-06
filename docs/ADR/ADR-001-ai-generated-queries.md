# ADR-001: AI-Generated Queries Over Hardcoded KQL

**Date**: February 6, 2026  
**Status**: Accepted  
**Decision Makers**: Development Team

---

## Context

The system needs to query Azure Log Analytics for PIM activations and user activities. There are several approaches to generating Kusto Query Language (KQL) queries:

1. **Hardcoded queries**: Pre-written KQL stored as string templates
2. **Query builder pattern**: Programmatic API to construct queries
3. **AI generation**: Use Azure OpenAI to generate queries from natural language

## Decision

**We will use Azure OpenAI (GPT-4) to dynamically generate all KQL queries from natural language task descriptions.**

No KQL queries will be hardcoded in the codebase. All queries are generated at runtime by passing task descriptions to the AI model.

## Rationale

### Advantages of AI Generation

1. **Flexibility**: Can handle arbitrary query requirements without code changes
   - User asks "show me failed logins" → AI generates appropriate KQL
   - No need to anticipate every possible query pattern

2. **Self-Correction**: When queries fail, AI can analyze errors and fix them
   - Syntax errors automatically corrected
   - Schema mismatches resolved dynamically

3. **Natural Language Interface**: Non-technical users can query data
   - No KQL knowledge required
   - Conversational interface possible

4. **Reduced Maintenance**: Schema changes don't require code updates
   - AI adapts to new table structures
   - No brittle string templates to maintain

5. **Context Awareness**: AI can incorporate conversation history
   - "Show me more" → AI understands previous context
   - Time ranges automatically preserved across queries

### Disadvantages Accepted

1. **Latency**: Each query requires AI generation (1-3 seconds)
   - Acceptable trade-off for flexibility
   - Caching could be added later if needed

2. **Cost**: Azure OpenAI API calls have per-token pricing
   - ~0.5-2 cents per query (depending on model)
   - Acceptable for typical usage patterns (10-100 queries/day)

3. **Dependency**: Requires Azure OpenAI service availability
   - Critical dependency, but Azure SLA is 99.9%
   - Could add hardcoded fallback queries (not implemented)

4. **Unpredictability**: AI might generate unexpected queries
   - Mitigated by structured prompts with table schemas
   - Temperature set to 0.1 (low creativity)
   - Queries logged for audit

## Implementation

```python
# query/generator.py
class QueryGenerator:
    def generate_kusto_query(self, task_description: str) -> str:
        system_prompt = """
        You are an expert Kusto query writer.
        Generate syntactically correct KQL queries.
        ALWAYS use ago() for time filters, never hardcode dates.
        
        Available tables:
        - AuditLogs: PIM events, user authentication
        - AzureActivity: Resource management operations
        """
        
        response = self.client.chat.completions.create(
            model=self.deployment_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": task_description}
            ],
            temperature=0.1  # Low creativity for consistency
        )
        return response.choices[0].message.content
```

## Consequences

### Positive

- Enables natural language interface
- Reduces code maintenance burden
- Allows for complex, context-aware queries
- Self-healing when queries fail

### Negative

- Higher operational cost (AI API usage)
- Increased latency per query
- New failure mode (AI service outage)
- Requires careful prompt engineering

### Neutral

- Need to monitor AI-generated queries for quality
- Query audit trail automatically available (all queries logged)

## Alternatives Considered

### Alternative 1: Hardcoded Query Templates

```python
QUERY_TEMPLATES = {
    "pim_scan": """
    AuditLogs
    | where TimeGenerated >= ago({lookback}d)
    | where OperationName contains "PIM activation"
    ...
    """
}
```

**Rejected because**:
- Requires anticipating all query patterns
- Schema changes require code updates
- No flexibility for user-specific queries
- No self-correction capability

### Alternative 2: Query Builder Pattern

```python
query = (KustoQuery()
    .from_table("AuditLogs")
    .where("TimeGenerated", ">", ago(days=7))
    .where("OperationName", "contains", "PIM")
    .select(["TimeGenerated", "OperationName"])
)
```

**Rejected because**:
- Still requires programmatic query construction
- No natural language interface
- More code to maintain than AI generation
- No self-correction

### Alternative 3: Hybrid Approach

Use hardcoded queries for common patterns, AI for custom queries.

**Rejected because**:
- Adds complexity (two query paths)
- Still requires maintaining hardcoded queries
- Unclear when to use which approach
- Could reconsider if AI costs become prohibitive

## Related Decisions

- **ADR-002**: Time filtering in queries (not API parameters)
- **ADR-003**: Query retry with AI-powered correction

## Review

This decision should be reviewed if:
- Azure OpenAI costs exceed budget ($100/month threshold)
- AI query quality degrades (>10% failure rate)
- Latency becomes unacceptable (>5 seconds per query)
- Azure OpenAI service becomes unavailable frequently

---

**Approved by**: Development Team  
**Implementation Date**: January 2026  
**Last Reviewed**: February 6, 2026
