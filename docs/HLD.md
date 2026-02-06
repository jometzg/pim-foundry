# High-Level Design (HLD)
## Azure PIM Activity Audit Agent

**Document Version:** 2.0  
**Date:** January 9, 2024  
**Status:** Current System Documentation (Updated for AI Foundry Integration)

---

## 1. System Overview

The Azure PIM Activity Audit Agent is a Python CLI application that monitors Azure Privileged Identity Management (PIM) activations and correlates user activities during elevation periods. The system uses Azure OpenAI (GPT-4) to dynamically generate Kusto Query Language (KQL) queries, eliminating the need for hardcoded query patterns. **As of v2.0, the system supports Azure AI Foundry Agent Framework** for enhanced conversation management and tool orchestration.

### Purpose
- Detect when users activate privileged roles via Azure PIM
- Track what actions users perform during their elevated access periods
- Provide audit trails and activity correlation for security monitoring
- Enable natural language querying of PIM events and user activities

### Key Characteristics
- **AI-Driven Query Generation**: Uses GPT-4 to convert natural language → KQL dynamically
- **Agent Framework Support**: Optional Azure AI Foundry integration for advanced agent capabilities
- **Dual-Mode Architecture**: Automatic fallback between Foundry agent and direct query execution
- **Self-Correcting**: Automatically retries and fixes failed queries using AI
- **Zero Hardcoded Queries**: All KQL queries are generated at runtime
- **Persistent Conversations**: Full thread history with AI Foundry (vs. 5-exchange limit in legacy mode)
- **Dual-Mode Operation**: Interactive chat mode + automated batch mode

---

## 2. System Architecture

### 2.1 Component Modules

```
┌────────────────────────────────────────────────────────────────────┐
│                      Main Entry Point                              │
│                        (main.py)                                   │
└──────────────────────┬─────────────────────────────────────────────┘
                       │
          ┌────────────┴────────────┐
          │                         │
    ┌─────▼──────┐         ┌───────▼────────┐
    │ Chat Mode  │         │  Batch Mode    │
    │ (agent/)   │         │  (agent/)      │
    └─────┬──────┘         └───────┬────────┘
          │                        │
          │ (Auto-detect Foundry)  │ (Direct execution)
          ├────────────────────────┤
          │                        │
  ┌───────▼─────────┐              │
  │ FoundryAgent    │  [OPTIONAL]  │
  │ (AI Foundry)    │              │
  └───────┬─────────┘              │
          │                        │
  ┌───────▼──────────┐             │
  │  ToolHandlers    │             │
  └───────┬──────────┘             │
          │                        │
          └────────────┬───────────┘
                       │
          ┌────────────▼────────────────┐
          │                             │
    ┌─────▼─────────┐      ┌───────────▼────────┐
    │ PIM Detector  │      │ Activity Tracker   │
    │ (scanner/)    │      │ (correlator/)      │
    └─────┬─────────┘      └───────────┬────────┘
          │                            │
          └────────────┬───────────────┘
                       │
          ┌────────────▼──────────────┐
          │   Query Executor          │
          │   (query/executor.py)     │
          └────────────┬──────────────┘
                       │
          ┌────────────▼──────────────┐
          │   Query Generator         │
          │   (query/generator.py)    │
          └────────────┬──────────────┘
                       │
          ┌────────────▼──────────────┐
          │   Azure OpenAI (GPT-4)    │
          └───────────────────────────┘
```

### 2.2 Module Responsibilities

| Module | Location | Purpose |
|--------|----------|---------|
| **Configuration** | `src/config/` | Environment settings, Azure authentication |
| **AI Foundry Agent** | `src/agent/foundry_agent.py` | Optional: Azure AI Foundry agent wrapper (thread management, tool orchestration) |
| **Tool Definitions** | `src/tools/pim_tools.py` | FunctionTool definitions for AI Foundry agent |
| **Tool Handlers** | `src/tools/tool_handlers.py` | Tool execution logic bridging agent and core components |
| **Query Generation** | `src/query/generator.py` | AI-powered KQL query generation |
| **Query Execution** | `src/query/executor.py` | Execute queries, retry on failure |
| **PIM Detection** | `src/scanner/pim_detector.py` | Scan AuditLogs for PIM activations |
| **Activity Tracking** | `src/correlator/activity_tracker.py` | Track user actions during elevation |
| **User Interfaces** | `src/agent/` | Interactive chat + batch modes |
| **Report Formatting** | `src/report/formatter.py` | Generate markdown reports |

---

## 3. Data Stores and External Dependencies

### 3.1 Azure Services

| Service | Purpose | Access Pattern |
|---------|---------|----------------|
| **Azure OpenAI** | Generate/fix KQL queries using GPT-4 | REST API via Azure SDK |
| **Log Analytics Workspace** | Query AuditLogs and AzureActivity tables | Kusto Query Language (KQL) via Azure Monitor SDK |
| **Azure AD (Entra ID)** | Authentication via DefaultAzureCredential | OAuth2/Managed Identity |

### 3.2 Log Analytics Tables

#### AuditLogs Table
- **Purpose**: Contains PIM activation/deactivation events
- **Key Fields**:
  - `TimeGenerated`: Event timestamp
  - `OperationName`: Operation type (e.g., "PIM activation")
  - `InitiatedBy.user.userPrincipalName`: Email of user who activated role
  - `TargetResources[0].displayName`: Role name being activated
  - `CorrelationId`: Groups related PIM events
  - `ResultDescription`: Activation reason/justification
  - `AdditionalDetails`: Contains self-authorization flag

#### AzureActivity Table
- **Purpose**: Contains Azure resource management operations
- **Key Fields**:
  - `TimeGenerated`: Activity timestamp
  - `Caller`: User email/UPN who performed action
  - `ResourceId`: Target Azure resource
  - `OperationNameValue`: Action performed
  - `ResourceGroup`: Resource group name
  - `ActivityStatusValue`: Success/failure status

### 3.3 External Dependencies

```
azure-identity>=1.15.0        # Azure authentication
azure-monitor-query>=1.3.0    # Log Analytics queries
azure-ai-projects>=1.0.0b1    # Azure AI Foundry agent framework
azure-ai-inference>=1.0.0b1   # AI Foundry inference client
openai>=1.12.0                # Azure OpenAI client (direct mode fallback)
python-dotenv>=1.0.0          # Configuration management
pytest>=8.0.0                 # Testing framework
tabulate>=0.9.0               # Table formatting
```

---

## 4. Runtime Assumptions

### 4.1 Execution Environments

| Environment | Description | Authentication Method |
|-------------|-------------|----------------------|
| **Local Development** | Developer workstation | Azure CLI (`az login`) |
| **Azure VM** | Azure Virtual Machine | System-assigned Managed Identity |
| **Azure Functions** | Serverless compute | Managed Identity |
| **Container Apps** | Containerized deployment | Managed Identity |

### 4.2 Required RBAC Permissions

```
User/Identity → Azure OpenAI Resource
  ├─ Cognitive Services OpenAI User (Read/Generate)

User/Identity → Log Analytics Workspace
  ├─ Log Analytics Reader (Query access)
```

### 4.3 Environment Configuration

Required environment variables (stored in `.env` file):
- `AZURE_OPENAI_ENDPOINT`: Full URL to Azure OpenAI service
- `LOG_ANALYTICS_WORKSPACE_ID`: GUID of Log Analytics workspace
- `AZURE_OPENAI_DEPLOYMENT`: GPT-4 deployment name (default: "gpt-4")
- `LOG_LEVEL`: Logging verbosity (default: "INFO")

Optional (for Azure AI Foundry mode):
- `AZURE_AI_PROJECT_NAME`: Azure AI Foundry project name
- `AZURE_SUBSCRIPTION_ID`: Azure subscription ID
- `AZURE_RESOURCE_GROUP`: Azure resource group containing AI project

**Mode Selection**: If Foundry variables are set, ChatInterface automatically uses AI Foundry agent framework. Otherwise, falls back to direct query execution (legacy mode).

### 4.4 Runtime Characteristics

- **Python Version**: 3.11 or higher required
- **Startup Time**: ~2-3 seconds (authentication + client initialization)
- **Memory Footprint**: ~50-100 MB typical usage
- **Query Latency**: 
  - AI query generation: 1-3 seconds
  - Log Analytics query: 0.5-5 seconds depending on data volume
  - Total per-query: ~2-8 seconds
- **Concurrent Operations**: Single-threaded (sequential query execution)

### 4.5 Data Retention

- **Conversation History (Legacy Mode)**: Keeps last 5 exchanges in memory (not persisted)
- **Conversation History (Foundry Mode)**: Full thread history managed by Azure AI Foundry
- **Query Results**: Ephemeral (not cached or stored)
- **Logs**: Written to stdout (external logging system needed for persistence)

---

## 5. Key Architectural Decisions

### 5.1 AI-Generated Queries (No Hardcoded KQL)

**Decision**: Use Azure OpenAI to generate all KQL queries dynamically from natural language task descriptions.

**Rationale**:
- Flexibility to handle varied query requirements without code changes
- Self-correcting capability when queries fail
- Natural language interface for non-technical users
- Reduces maintenance burden of KQL query templates

**Trade-offs**:
- Adds 1-3 seconds latency per query (AI generation time)
- Requires Azure OpenAI service (cost + dependency)
- Query quality depends on AI model performance

**See**: [ADR-001: AI-Generated Queries](ADR/ADR-001-ai-generated-queries.md)

### 5.2 Dual-Mode Architecture (Foundry + Legacy)

**Decision**: Support both Azure AI Foundry agent framework and direct query execution with automatic mode selection.

**Rationale**:
- **Backward Compatibility**: Existing users without Foundry configuration continue working
- **Gradual Migration**: Users can adopt Foundry when ready
- **Zero Breaking Changes**: Existing integrations unaffected
- **Advanced Features**: Foundry users get persistent threads, better tool orchestration
- **Reduced Risk**: Fallback to legacy mode if Foundry unavailable

**Trade-offs**:
- Dual code paths increase maintenance complexity
- Users need to understand two operational modes
- Testing requires covering both paths

**Implementation**:
- ChatInterface detects Foundry configuration at runtime
- If `AZURE_AI_PROJECT_NAME`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP` are set → Foundry mode
- If Foundry vars missing → Legacy mode (direct query execution)

**See**: [ADR-005: Azure AI Foundry Migration](ADR/ADR-005-azure-ai-foundry-migration.md)

### 5.3 Time Filtering in Queries (Not API Parameters)

**Decision**: All time filters embedded in KQL queries using `ago()` function, not passed as API `timespan` parameter.

**Rationale**:
- More explicit and auditable (visible in query text)
- AI can reason about time ranges when generating queries
- Avoids confusion between query time filter and API parameter
- Consistent with Kusto query patterns

**Implementation**: `QueryExecutor.execute_query()` always passes `timespan=None` to API.

**See**: [ADR-002: Time Filtering in Queries](ADR/ADR-002-time-filtering-in-queries.md)

### 5.4 Self-Correcting Query Execution

**Decision**: Retry failed queries up to 3 times, using AI to analyze errors and generate fixes.

**Rationale**:
- KQL syntax errors can occur in AI-generated queries
- Schema mismatches can be corrected dynamically
- Improves reliability without manual intervention

**Failure Strategy**: After 3 attempts, log detailed error and return empty results (fail-safe behavior).

**See**: [ADR-003: Query Retry with AI Correction](ADR/ADR-003-query-retry-with-ai-correction.md)

---

## 6. Data Flow

### 6.1 PIM Activation Scan Flow (Foundry Mode)

```
1. User → "scan for PIM activations in last 24 hours"
2. ChatInterface → FoundryAgent.send_message(query)
3. FoundryAgent → AIProjectClient → Agent Runtime
4. Agent Runtime → Determine tool: scan_pim_activations
5. Agent Runtime → ToolHandlers.handle_scan_pim_activations(lookback_hours=24)
6. ToolHandlers → PIMDetector.scan_activations(24)
7. PIMDetector → QueryExecutor.execute_generated_query(task_description)
8. QueryExecutor → QueryGenerator → Azure OpenAI → [KQL Query]
9. QueryExecutor → Log Analytics API → [Query Results]
10. PIMDetector → [List of PIMActivation objects]
11. ToolHandlers → Format as JSON → Agent Runtime
12. Agent Runtime → Generate natural language response
13. User ← Display formatted results
```

### 6.2 PIM Activation Scan Flow (Legacy Mode)

```
1. User → "scan for PIM activations in last 24 hours"
2. ChatInterface → PIMDetector.scan_activations(24)
3. PIMDetector → QueryExecutor.execute_generated_query(task_description)
4. QueryExecutor → QueryGenerator.generate_kusto_query(task_description)
5. QueryGenerator → Azure OpenAI → [KQL Query]
6. QueryExecutor → Log Analytics API → [Query Results]
7. PIMDetector → Parse results → [List of PIMActivation objects]
8. ChatInterface → ReportFormatter → [Markdown output]
9. User ← Display results
```

### 6.3 Activity Correlation Flow (Both Modes)

```
1. User → "What did user@domain.com do?"
2. ChatInterface → ActivityTracker.get_user_activities(activation)
3. ActivityTracker → QueryExecutor.execute_generated_query(task_description)
   Task: "Find AzureActivity where Caller == 'user@domain.com' 
          AND TimeGenerated between activation_time and expiration_time"
4. QueryExecutor → [Same AI generation flow]
5. ActivityTracker → Parse results → [List of UserActivity objects]
6. ChatInterface → ReportFormatter → [Activity timeline]
7. User ← Display activities
```

---

## 7. Security Considerations

### 7.1 Authentication & Authorization

- Uses Azure DefaultAzureCredential (industry standard)
- No credentials stored in code or configuration files
- Supports multiple auth methods (Azure CLI, Managed Identity, Service Principal)
- Follows principle of least privilege (read-only access)

### 7.2 Data Handling

- No PII/sensitive data stored persistently
- Query results held in memory only during execution
- Conversation history limited to 5 recent exchanges (ephemeral)
- No data transmitted outside Azure tenant

### 7.3 Audit Trail

- All queries logged with task descriptions
- Execution times and error details captured
- Query failures logged for security review
- Can be integrated with external SIEM systems via log forwarding

---

## 8. Operational Characteristics

### 8.1 Availability

- **Single Point of Failure**: Dependent on Azure OpenAI and Log Analytics availability
- **Error Handling**: Graceful degradation (returns empty results on failure)
- **Retry Strategy**: 3 attempts with AI-powered correction

### 8.2 Scalability

- **Current Design**: Single-threaded, synchronous execution
- **Bottlenecks**: AI query generation (1-3s per query), Log Analytics response time
- **Scaling Limitations**: Not designed for high-concurrency scenarios
- **Suitable For**: Interactive single-user sessions, scheduled batch scans

### 8.3 Monitoring

- Structured logging to stdout (JSON-compatible)
- Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
- Key metrics logged:
  - Query generation time
  - Query execution time
  - Number of results returned
  - Retry attempts
  - Error details

---

## 9. Deployment Models

### 9.1 Interactive Developer Workstation

```bash
# Runs on developer laptop with Azure CLI authentication
python main.py --mode chat
```

**Use Case**: Ad-hoc investigations, testing, development

### 9.2 Automated Batch Scanning

```bash
# Scheduled via cron/Task Scheduler
python main.py --mode batch >> /var/log/pim-audit.log
```

**Use Case**: Regular compliance reports, scheduled audits

### 9.3 Azure Function (Future)

```python
# Triggered by HTTP request or timer
# Uses Managed Identity for authentication
```

**Use Case**: Serverless API endpoint, event-driven monitoring

---

## 10. Known Limitations

1. **Sequential Processing**: Queries execute one at a time (no parallelization)
2. **No Query Caching**: Each query regenerated by AI (no query plan cache)
3. **Memory-Only History**: Conversation context lost on restart
4. **Single Workspace**: Only queries one Log Analytics workspace
5. **No Alerting**: Reports only (no proactive notifications)
6. **AI Dependency**: Requires Azure OpenAI availability

---

## 11. Future Considerations

- Multi-workspace querying
- Query result caching
- Persistent conversation history (database)
- Alerting and notifications
- API/webhook interface
- Performance optimization (query parallelization)
- Advanced analytics (anomaly detection)

---

**Document Owner**: Development Team  
**Last Updated**: February 6, 2026  
**Next Review**: Upon architectural changes
