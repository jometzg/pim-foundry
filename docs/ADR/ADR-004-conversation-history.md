# ADR-004: Conversation History for Context-Aware Querying

**Date**: February 6, 2026  
**Status**: Accepted  
**Decision Makers**: Development Team

---

## Context

In an interactive chat interface, users often ask follow-up questions that depend on previous context:

- User: "Scan last 48 hours"
- User: "Show me more details" ← What time range? What about?

Without memory, the agent would need to ask clarifying questions or generate incorrect queries. We need a way to maintain conversation context across multiple interactions.

## Decision

**Maintain an in-memory conversation history storing the last 5 query exchanges. Pass this history to the AI when generating new queries to provide context awareness.**

```python
# agent/chat_interface.py
class ChatInterface:
    def __init__(self, settings: Settings):
        self.conversation_history: List[Dict[str, str]] = []  # Last 5 exchanges
        self.MAX_HISTORY = 5
    
    def _add_to_history(self, query: str, context: str, result_count: int):
        self.conversation_history.append({
            "timestamp": datetime.now(),
            "query": query,
            "context": context,
            "result_count": result_count
        })
        
        # Keep only last 5
        if len(self.conversation_history) > self.MAX_HISTORY:
            self.conversation_history.pop(0)
```

## Rationale

### Why Conversation History?

1. **Natural Conversation Flow**
   ```
   User: "Scan last 48 hours"
   Agent: [Shows 3 PIM activations]
   
   User: "What did the first user do?"
   Agent: [Knows "first user" refers to results from previous scan]
   
   User: "Show me events from the same time range in AzureActivity"
   Agent: [Remembers time range was 48 hours]
   ```

2. **Avoids Repetitive Questions**
   - User doesn't need to repeat time ranges
   - User doesn't need to repeat user names
   - Agent maintains context automatically

3. **Better AI Query Generation**
   - AI sees previous queries in context
   - Can reference "last scan" or "same time period"
   - Generates more accurate queries

4. **User Experience**
   - Feels like talking to a person
   - Natural language works better
   - Fewer clarification questions needed

### Why Last 5 Exchanges Only?

- **Token Limit**: AI prompts have token limits (~8K for GPT-4)
  - Full history could exceed limits in long sessions
  - Last 5 is typically 500-1000 tokens
  
- **Relevance**: Older context becomes less relevant
  - User's intent shifts over time
  - Too much history can confuse AI
  
- **Memory**: In-memory storage is simple
  - 5 exchanges ≈ 1-2 KB memory
  - Negligible impact on performance

- **Empirical**: 5 exchanges covers typical conversation patterns
  - Most follow-ups refer to last 1-3 exchanges
  - Rarely need context from 10+ queries ago

### Why In-Memory (Not Persistent)?

**Decision**: Don't persist conversation history to database or disk

**Reasons**:
- **Simplicity**: No database required
- **Privacy**: Conversation data not retained after session
- **Ephemeral Nature**: Each session is independent investigation
- **No Multi-User**: Single-user CLI tool (not multi-tenant service)

**Trade-off Accepted**: Conversation context lost on restart
- Acceptable for CLI tool (sessions are short)
- Can be added later if needed (future enhancement)

## Implementation

### Data Structure

```python
conversation_history: List[Dict[str, Any]] = [
    {
        "timestamp": datetime(2026, 2, 6, 10, 0, 0),
        "query": "scan last 48 hours",
        "context": "Querying PIM activations for last 48 hours (2 days)",
        "result_count": 3
    },
    {
        "timestamp": datetime(2026, 2, 6, 10, 1, 30),
        "query": "what did john.doe@contoso.com do?",
        "context": "Querying activities for john.doe@contoso.com during elevation",
        "result_count": 12
    },
    # ... up to 5 entries
]
```

### Context Building

```python
def _build_query_context(self) -> str:
    """Build context string from conversation history."""
    if not self.conversation_history:
        return ""
    
    context_lines = ["Conversation History (last {} exchanges):".format(
        len(self.conversation_history)
    )]
    
    for entry in self.conversation_history:
        timestamp = entry["timestamp"].strftime("%H:%M:%S")
        context_lines.append(
            f"[{timestamp}] User asked: \"{entry['query']}\" "
            f"→ {entry['result_count']} results"
        )
        context_lines.append(f"  Context: {entry['context']}")
    
    context_lines.append("\nIMPORTANT: If the user mentions a time range in a "
                        "previous query, assume that time range applies to "
                        "follow-up questions unless they specify a different "
                        "time range.")
    
    return "\n".join(context_lines)
```

### Usage in Query Generation

```python
def _handle_user_query(self, query: str):
    """Handle generic user query with conversation context."""
    context = self._build_query_context()  # Include last 5 exchanges
    
    results = self.executor.execute_generated_query(
        task_description=query,
        context=context  # Pass to AI
    )
    
    # Add this query to history
    self._add_to_history(
        query=query,
        context=f"User query: {query}",
        result_count=len(results)
    )
```

## Consequences

### Positive

- **Better UX**: Users can ask follow-up questions naturally
- **Fewer Errors**: AI has context to disambiguate vague queries
- **Time Range Continuity**: Automatically preserves time ranges across queries
- **Less Typing**: Users don't repeat context
- **More Natural**: Feels like conversation, not command-line

### Negative

- **Memory Usage**: ~1-2 KB per session (negligible)
- **Context Lost on Restart**: Each new session starts fresh
- **No Persistence**: Can't resume previous investigations
- **Prompt Token Cost**: Extra ~500-1000 tokens per query (minor cost increase)

### Neutral

- History visible via `history` command
- Could be extended to persistent storage later
- Simple implementation (just a list in memory)

## Example Conversation with Context

### Without History (Poor Experience)

```
User: scan last 48 hours
Agent: [Shows 3 activations]

User: show me more
Agent: ❌ "More of what? Please be more specific."

User: what time range did I ask for?
Agent: ❌ "I don't remember. Please specify a time range."
```

### With History (Good Experience)

```
User: scan last 48 hours
Agent: [Shows 3 activations for 48-hour window]

User: show me activities for john.doe@contoso.com
Agent: ✅ [Queries activities for 48-hour window automatically]
       [Knows john.doe@contoso.com was in previous results]

User: show me the same for jane.smith@contoso.com
Agent: ✅ [Queries activities for jane.smith@contoso.com, same 48-hour window]
       [Understands "same" refers to previous query pattern]

User: history
Agent: [Shows last 3 exchanges with timestamps and result counts]
```

## Context Awareness Examples

### Example 1: Time Range Preservation

```
History:
  [10:00:00] User: "scan last 7 days" → 5 results

Current Query: "show me failed operations"

AI receives:
  Context: "Previous scan covered 7 days (ago(7d))"
  Task: "show me failed operations"

AI generates:
  AzureActivity
  | where TimeGenerated >= ago(7d)  ← Preserves time range
  | where ActivityStatusValue == "Failed"
```

### Example 2: User Reference

```
History:
  [10:00:00] User: "scan" → 3 results (including john.doe@contoso.com)

Current Query: "what did john do?"

AI receives:
  Context: "Previous results included john.doe@contoso.com"
  Task: "what did john do?"

AI generates:
  AzureActivity
  | where Caller == "john.doe@contoso.com"  ← Resolves "john" to full email
```

### Example 3: Pattern Continuation

```
History:
  [10:00:00] User: "scan last 24 hours" → 2 results
  [10:01:00] User: "activities for user1@contoso.com" → 8 results

Current Query: "same for user2@contoso.com"

AI receives:
  Context: "Previous query was activities for specific user"
  Task: "same for user2@contoso.com"

AI generates:
  AzureActivity
  | where TimeGenerated >= ago(24h)  ← Same time range
  | where Caller == "user2@contoso.com"  ← Same query pattern
```

## Edge Cases

### Empty History (First Query)

```python
if not self.conversation_history:
    context = ""  # No context available
```

AI generates query without context (uses defaults from system prompt).

### Conflicting Context

```
History: [10:00] "scan last 24 hours"
Current: "scan last 7 days"  ← Explicit time range overrides history
```

AI prompt includes instruction: "If user specifies new time range, use that instead of history."

### Ambiguous References

```
History: [10:00] "scan" → 5 users
Current: "what did they do?"  ← Who is "they"?
```

AI might:
- Ask for clarification (return message: "Which user?")
- Query all 5 users (generate 5 separate queries)
- Choose first user from list (with note)

Implementation handles this case-by-case (depends on AI interpretation).

## Monitoring

### Metrics to Track

1. **Context Utilization Rate**: How often AI uses conversation history
   - Look for time range preservation in generated queries
   - Check if AI references previous results

2. **Clarification Requests**: How often AI can't resolve ambiguity
   - Target: <10% of queries need clarification
   - If higher, history might not be providing enough context

3. **History Command Usage**: How often users check history
   - Indicates if users trust context system
   - Low usage = good (system works transparently)

## Related Decisions

- **ADR-001**: AI-generated queries (enables context-aware generation)
- **ADR-002**: Time filtering in queries (history preserves time ranges)

## Alternatives Considered

### Alternative 1: No History (Stateless)

Each query independent, no context.

**Rejected because**:
- Poor user experience (can't ask follow-ups)
- Forces users to repeat context
- Not conversational

### Alternative 2: Persistent Database Storage

Store conversation history in database for multi-session access.

**Rejected for MVP because**:
- Adds complexity (database dependency)
- Not needed for single-user CLI tool
- Privacy concerns (storing user queries)
- Can be added later as enhancement

**Future Consideration**: If tool becomes multi-user service or long-running daemon.

### Alternative 3: Unlimited History

Keep all queries from session start.

**Rejected because**:
- Token limit constraints (AI prompt size)
- Older context less relevant
- Could confuse AI with too much information
- Memory growth over long sessions

### Alternative 4: Semantic History (Vector Search)

Store conversation history in vector database, retrieve relevant context.

**Rejected for MVP because**:
- Over-engineered for simple CLI tool
- Adds significant complexity
- Last 5 exchanges sufficient for typical usage
- Can consider if history becomes critical bottleneck

## Review Criteria

This decision should be reviewed if:
- Users frequently complain about lost context
- Sessions exceed 50+ queries (history limit too small)
- Tool becomes multi-user service (need persistent history)
- AI context window increases significantly (could store more history)
- Privacy requirements mandate no in-memory data retention

## Future Enhancements

1. **Persistent History**: Store in SQLite for multi-session access
2. **History Export**: Save conversation logs to file
3. **Selective History**: Tag important exchanges (user can mark "remember this")
4. **Shared History**: Multi-user collaboration (shared context)
5. **History Search**: Query previous conversations (vector search)

---

**Approved by**: Development Team  
**Implementation Date**: January 2026  
**Last Reviewed**: February 6, 2026  
**Related Documentation**: `CONVERSATION_HISTORY.md`
