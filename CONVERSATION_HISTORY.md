# Conversation History & Context Maintenance

## Overview
The agent now maintains conversation history across queries to provide context continuity, especially for time ranges and previous requests.

## How It Works

### 1. Automatic History Tracking
Every query and result is stored in `conversation_history`:
- User's question or command
- Summary of results
- Time range information (when applicable)

### 2. Context Passing to AI
When generating queries, the agent passes the last 5 conversations as context with explicit instructions:
- Previous user queries
- Previous results
- **Special instruction**: Continue using time ranges from previous queries unless user specifies otherwise

### 3. Smart Time Range Memory
Example conversation flow:

```
User: Show me PIM activations in the last 10 days
Agent: [Generates query with ago(10d)]

User: Show me failed operations
Agent: [Remembers "last 10 days" and uses ago(10d) again]

User: Show me PIM activations in the last 3 days
Agent: [Updates to ago(3d) for this and subsequent queries]
```

## New Commands

### `history` or `context`
View your recent conversation history:
```
> history

📜 Conversation History:

1. 👤 You: Show me PIM activations in the last 10 days
   🤖 Result: Found 3 result(s)

2. 👤 You: Show me failed operations
   🤖 Result: Found 5 result(s)

Total: 2 conversation(s)

💡 The agent uses this history to maintain context across queries.
```

## Implementation Details

### Conversation Storage
Each entry contains:
```python
{
    "user": "Show me PIM activations in the last 10 days",
    "result": "Found 3 result(s) (latest: 2026-02-05 10:30:00)"
}
```

### Context Building
The `_build_query_context()` method:
1. Takes last 5 conversations
2. Formats them for the AI
3. Adds explicit instruction about time range continuity

### Where History is Stored
- Generic queries via `_handle_query()`: ✅ Stored
- User activity queries via `_handle_user_activity_query()`: ✅ Stored
- Scan command via `_handle_scan()`: ❌ Not stored (could be added if needed)
- Errors: ✅ Stored with error message

## Benefits

1. **Natural Conversations**: Users don't need to repeat themselves
2. **Time Range Persistence**: Specify once, use multiple times
3. **Context-Aware Queries**: AI understands what "they" refers to
4. **Better UX**: More like chatting with a human analyst

## Example Session

```
> Show me PIM activations in the last 10 days

🤔 Analyzing query...

Found 3 result(s):
[Results displayed]

> Show me failed operations

🤔 Analyzing query...
[Agent remembers "last 10 days" and generates: ago(10d)]

Found 5 result(s):
[Results displayed]

> What about successful ones?

🤔 Analyzing query...
[Agent remembers "last 10 days" and successful = opposite of failed]

Found 15 result(s):
[Results displayed]

> history

📜 Conversation History:

1. 👤 You: Show me PIM activations in the last 10 days
   🤖 Result: Found 3 result(s)

2. 👤 You: Show me failed operations
   🤖 Result: Found 5 result(s)

3. 👤 You: What about successful ones?
   🤖 Result: Found 15 result(s)
```

## Technical Notes

- History limit: Last 5 conversations passed to AI (to avoid token limits)
- Full history shown in `history` command (no limit)
- History resets when agent is restarted
- No persistence to disk (could be added for long-term sessions)

## Future Enhancements

Potential improvements:
1. **Persistence**: Save history to file between sessions
2. **Clear Command**: `clear history` to reset context
3. **Export**: Save conversation history to report
4. **Smart Summarization**: Compress old history for long sessions
