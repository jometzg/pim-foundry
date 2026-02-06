# ADR-005: Migration to Azure AI Foundry Agent Framework

**Status:** ✅ Accepted  
**Date:** 2024-01-09  
**Decision Makers:** Development Team  
**Context:** Integration of Azure AI Foundry agent capabilities

---

## Context and Problem Statement

The PIM Foundry agent was initially built using direct Azure OpenAI API calls with custom conversation management, tool orchestration, and state tracking. While functional, this approach required significant custom code for:

1. **Conversation Management**: Manual history tracking with limited storage (last 5 exchanges)
2. **Tool Orchestration**: Custom routing logic for different query types
3. **State Management**: Manual activation caching and user tracking
4. **Error Handling**: Custom retry logic and error recovery

**Question**: Should we migrate to Azure AI Foundry Agent Framework to leverage built-in agent capabilities, or continue with the custom implementation?

---

## Decision Drivers

### Technical Factors
- **Maintenance Burden**: Custom conversation and tool management code requires ongoing maintenance
- **Scalability**: Current in-memory history doesn't scale for long conversations
- **Agent Capabilities**: Foundry provides advanced features (multi-turn conversation, tool chaining, structured outputs)
- **Integration**: Native Azure integration with Azure AI Studio, monitoring, and tracing

### Business Factors
- **Time to Market**: Foundry abstracts complexity, reducing development time for new features
- **Enterprise Support**: Microsoft-supported framework with guaranteed updates
- **Cost Efficiency**: Optimized token usage through managed conversation context
- **Future-Proofing**: Aligns with Microsoft's strategic direction for AI agents

### User Experience
- **Improved Conversations**: Better context retention across multiple queries
- **Natural Interactions**: Foundry's agent runtime handles ambiguous queries more effectively
- **Tool Discovery**: Agent can intelligently select and combine tools based on user intent

---

## Considered Options

### Option 1: Keep Custom Implementation ❌
**Pros:**
- No migration effort required
- Full control over implementation details
- No dependency on new Azure services

**Cons:**
- Ongoing maintenance burden for conversation management
- Limited conversation history (5 exchanges)
- Custom tool routing becomes complex as features grow
- No native Azure AI Studio integration for monitoring
- Manual implementation of advanced agent patterns (tool chaining, multi-step reasoning)

### Option 2: Migrate to Azure AI Foundry Agent Framework ✅ **SELECTED**
**Pros:**
- **Built-in Conversation Management**: Persistent threads with full history
- **Automatic Tool Orchestration**: Agent runtime handles tool selection and execution
- **Native Azure Integration**: Monitoring, tracing, and debugging through Azure AI Studio
- **Enterprise Support**: Microsoft-supported framework with SLA
- **Future-Proof**: Access to new agent capabilities (multi-agent orchestration, RAG, etc.)
- **Reduced Code**: Remove ~200 lines of custom conversation/tool logic

**Cons:**
- **Migration Effort**: ~14 days to refactor and test
- **New Dependency**: Requires Azure AI Project resource (additional Azure service)
- **Learning Curve**: Team needs to learn Foundry SDK patterns
- **Beta Dependency**: `azure-ai-inference` currently in beta (1.0.0b1)

### Option 3: Hybrid Approach (Foundry for Chat, Custom for Batch) ⚠️ **PARTIAL**
**Pros:**
- Lower migration risk (only chat mode affected)
- Backward compatibility for batch mode
- Gradual team learning curve

**Cons:**
- **Code Divergence**: Two different patterns for similar functionality
- **Maintenance Overhead**: Need to maintain both custom and Foundry code paths
- **Complexity**: Conditional logic increases codebase complexity

---

## Decision Outcome

**Chosen Option: Option 2 (Migrate to Azure AI Foundry Agent Framework) with backward compatibility fallback**

### Implementation Strategy

1. **Dual-Mode Architecture**: ChatInterface automatically detects Foundry configuration
   - **Foundry Mode**: If `AZURE_AI_PROJECT_NAME`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP` are configured
   - **Legacy Mode**: Falls back to direct query execution if Foundry vars missing

2. **New Components Created**:
   - `src/tools/pim_tools.py`: FunctionTool definitions for the agent
   - `src/tools/tool_handlers.py`: Tool execution logic bridging agent and existing components
   - `src/agent/foundry_agent.py`: FoundryAgent wrapper managing AIProjectClient
   - `tests/test_foundry_integration.py`: Integration tests with mocked Azure services

3. **Modified Components**:
   - `src/config/settings.py`: Added optional Foundry configuration fields
   - `src/agent/chat_interface.py`: Added Foundry detection and routing
   - `.env.template`: Added Foundry environment variables

4. **Unchanged Components** (Backward Compatibility):
   - `src/agent/batch_mode.py`: Continues using direct execution (non-interactive)
   - `src/query/generator.py`: Still used by both modes
   - `src/scanner/pim_detector.py`: Core logic unchanged
   - All existing tests remain functional

### Migration Timeline

| Phase | Description | Duration | Status |
|-------|-------------|----------|--------|
| 1 | Update dependencies | 0.5 days | ✅ Completed |
| 2 | Create tool definitions | 1 day | ✅ Completed |
| 3 | Create tool handlers | 2 days | ✅ Completed |
| 4 | Create Foundry agent wrapper | 2 days | ✅ Completed |
| 5 | Update settings/config | 1 day | ✅ Completed |
| 6 | Refactor ChatInterface | 2 days | ✅ Completed |
| 7 | Create integration tests | 2 days | ✅ Completed |
| 8 | Update documentation | 1 day | ⏳ In Progress |
| 9 | UAT and bug fixes | 2 days | Pending |

**Total Effort**: ~14 days

---

## Consequences

### Positive

1. **Reduced Maintenance**: Remove custom conversation and tool orchestration code
2. **Better UX**: Persistent conversation threads with full history (not limited to 5 exchanges)
3. **Enhanced Monitoring**: Azure AI Studio integration for agent observability
4. **Future Features**: Easy adoption of RAG, multi-agent, and knowledge base features
5. **Zero Breaking Changes**: Backward compatibility ensures existing users unaffected

### Negative

1. **New Azure Resource Required**: Users wanting Foundry features need Azure AI Project
2. **Cost Increase**: Additional Azure resource (though minimal - pay-per-use)
3. **Dependency on Beta SDK**: `azure-ai-inference@1.0.0b1` may have stability issues
4. **Configuration Complexity**: More environment variables to configure

### Neutral

1. **Dual Code Paths**: Foundry and legacy modes coexist (increases complexity slightly)
2. **Learning Curve**: Team needs Foundry SDK knowledge for future enhancements
3. **Testing Overhead**: Need to test both Foundry and legacy modes

---

## Implementation Details

### Architecture Changes

**Before (Custom Implementation)**:
```
ChatInterface → QueryExecutor → PIMDetector → LogAnalytics
                ↓
            Custom conversation history (in-memory)
            Custom tool routing (if/else logic)
```

**After (Foundry Framework)**:
```
ChatInterface → FoundryAgent → AIProjectClient → Agent Runtime
                      ↓                ↓
                ToolHandlers      Conversation Threads (persistent)
                      ↓
         PIMDetector/ActivityTracker → LogAnalytics
```

### Tool Definitions

Three FunctionTools defined for the agent:

1. **scan_pim_activations**: Scans for PIM role activations
   - Parameter: `lookback_hours` (1-720, default 24)
   - Returns: JSON with activation count and details

2. **get_user_activities**: Retrieves user activities during elevation
   - Parameters: `user_email` (required), `correlation_id` (optional)
   - Returns: JSON with activities and elevation window

3. **query_log_analytics**: Executes custom Log Analytics queries
   - Parameters: `query_description` (required), `time_range` (optional)
   - Returns: JSON with query results

### Configuration

**Required for Foundry Mode**:
```bash
AZURE_AI_PROJECT_NAME=your-ai-project-name
AZURE_SUBSCRIPTION_ID=00000000-0000-0000-0000-000000000000
AZURE_RESOURCE_GROUP=your-resource-group
```

**Legacy Mode** (no Foundry vars): Falls back to direct query execution automatically.

---

## Validation

### Success Criteria

- [x] All existing unit tests pass (23/23)
- [x] New integration tests added for Foundry (12 tests)
- [x] ChatInterface auto-detects Foundry configuration
- [x] Backward compatibility verified (legacy mode works)
- [x] No breaking changes to existing interfaces
- [ ] UAT with real Azure AI Project (pending)

### Rollback Plan

If issues arise post-migration:
1. User removes Foundry environment variables
2. Agent automatically falls back to legacy mode
3. No code changes required (dual-mode architecture)

---

## Related Decisions

- **ADR-001**: AI-Generated Queries (still used by both modes)
- **ADR-002**: Time Filtering in Queries (unchanged)
- **ADR-003**: Query Retry with AI Correction (still used by ToolHandlers)
- **ADR-004**: Conversation History (superseded by Foundry threads, but legacy mode still uses it)

---

## References

- [Azure AI Foundry Documentation](https://learn.microsoft.com/azure/ai-studio/)
- [Azure AI Agent Framework Guide](https://learn.microsoft.com/azure/ai-services/openai/how-to/agent)
- [azure-ai-projects SDK](https://pypi.org/project/azure-ai-projects/)
- [azure-ai-inference SDK](https://pypi.org/project/azure-ai-inference/)

---

## Notes

- Migration completed: 2024-01-09
- Backward compatibility maintained for users without Foundry configuration
- BatchMode intentionally kept on legacy path (non-interactive use case)
- Future enhancements: RAG integration, multi-agent orchestration, knowledge base
