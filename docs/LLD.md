# Low-Level Design (LLD)
## Azure PIM Activity Audit Agent

**Document Version:** 1.0  
**Date:** February 6, 2026  
**Status:** Current System Documentation

---

## 1. Module Structure

### 1.1 Directory Layout

```
pim-foundry/
├── main.py                          # Entry point, CLI argument parsing
├── src/
│   ├── config/
│   │   ├── settings.py              # Settings dataclass, environment loading
│   │   └── auth.py                  # Azure authentication wrapper
│   ├── query/
│   │   ├── generator.py             # AI-powered KQL query generation
│   │   └── executor.py              # Query execution with retry logic
│   ├── scanner/
│   │   └── pim_detector.py          # PIM activation detection
│   ├── correlator/
│   │   └── activity_tracker.py      # User activity correlation
│   ├── agent/
│   │   ├── chat_interface.py        # Interactive chat mode
│   │   └── batch_mode.py            # Automated batch scanning
│   └── report/
│       └── formatter.py             # Markdown report generation
└── tests/
    ├── conftest.py                  # Pytest fixtures
    ├── test_config.py               # Configuration tests
    ├── test_pim_detector.py         # PIM detection tests
    └── test_formatter.py            # Formatting tests
```

---

## 2. Core Classes and Services

### 2.1 Configuration Module (`src/config/`)

#### `Settings` (settings.py)

**Responsibility**: Load and validate environment configuration

```python
@dataclass
class Settings:
    azure_openai_endpoint: str
    log_analytics_workspace_id: str
    azure_openai_deployment: str = "gpt-4"
    log_level: str = "INFO"
    
    @classmethod
    def load(cls) -> "Settings"
    # Loads from .env file using python-dotenv
```

**Key Methods**:
- `load()`: Static factory method, reads `.env` file
- `validate_settings(settings)`: Validates URL format, GUID format, log levels

**Dependencies**: 
- `python-dotenv` for environment variable loading
- No external Azure dependencies

**Error Handling**:
- Raises `ValueError` if required variables missing
- Validates GUID format (36 chars, 4 hyphens)
- Validates HTTPS URL format

---

#### `AzureAuthenticator` (auth.py)

**Responsibility**: Create authenticated Azure clients

```python
class AzureAuthenticator:
    def __init__(self, settings: Settings)
    
    @property
    def credential(self) -> DefaultAzureCredential
    
    @property
    def openai_client(self) -> AzureOpenAI
    
    @property
    def logs_client(self) -> LogsQueryClient
```

**Key Methods**:
- `credential`: Lazy-loaded DefaultAzureCredential (tries Azure CLI → Managed Identity → Environment)
- `openai_client`: Lazy-loaded Azure OpenAI client for GPT-4 API calls
- `logs_client`: Lazy-loaded Log Analytics client for KQL queries

**Authentication Chain**:
1. Azure CLI token (`az login`)
2. Managed Identity (Azure VM/Container Apps)
3. Environment variables (AZURE_CLIENT_ID, AZURE_CLIENT_SECRET)
4. Visual Studio Code authentication

**Caching**: All clients cached after first access (property pattern)

---

### 2.2 Query Module (`src/query/`)

#### `QueryGenerator` (generator.py)

**Responsibility**: Generate KQL queries from natural language using GPT-4

```python
class QueryGenerator:
    def __init__(self, openai_client: AzureOpenAI, deployment_name: str)
    
    def generate_kusto_query(
        self, 
        task_description: str, 
        context: Optional[str] = None
    ) -> str
    
    def fix_query(
        self, 
        broken_query: str, 
        error_message: str
    ) -> str
```

**Key Data**:
- `AUDIT_LOGS_SCHEMA`: Embedded table schema for AuditLogs (string constant)
- `AZURE_ACTIVITY_SCHEMA`: Embedded table schema for AzureActivity

**AI Prompt Structure**:
```
System Prompt:
  - Role: "Expert Kusto query writer"
  - Rules: Always use ago() for time filters, never hardcode dates
  - Schema: Embedded table schemas (AuditLogs, AzureActivity)
  
User Prompt:
  - Task description (natural language)
  - Optional context (previous errors, conversation history)
  
Response: Pure KQL query (no markdown, no code blocks)
```

**AI Parameters**:
- Temperature: 0.1 (low creativity, high consistency)
- Model: GPT-4 (deployment name from settings)
- Timeout: Default Azure SDK timeout (~60s)

**Error Handling**:
- Raises exception if AI call fails (caught by executor)
- Logs task description and generated query at INFO level

---

#### `QueryExecutor` (executor.py)

**Responsibility**: Execute KQL queries with self-correction retry logic

```python
class QueryExecutor:
    MAX_RETRIES = 3
    
    def __init__(
        self,
        logs_client: LogsQueryClient,
        query_generator: QueryGenerator,
        workspace_id: str
    )
    
    def execute_query(
        self, 
        query: str, 
        timespan: Optional[timedelta] = None
    ) -> List[Dict[str, Any]]
    
    def execute_generated_query(
        self,
        task_description: str,
        timespan: Optional[timedelta] = None,
        context: Optional[str] = None
    ) -> List[Dict[str, Any]]
```

**Execution Flow**:
```
1. execute_generated_query(task_description) called
2. QueryGenerator generates KQL query
3. execute_query(query, timespan=None) called
4. Log Analytics API request
5. If success → Parse results → Return list of dicts
6. If failure → Extract error message
7. QueryGenerator.fix_query(query, error)
8. Retry with fixed query (up to MAX_RETRIES)
9. After 3 failures → Log error, return empty list
```

**Important Implementation Detail**:
- `timespan` parameter **ALWAYS ignored** (passed as `None` to API)
- Time filtering **MUST** be in KQL query using `ago()` function
- This is a critical architectural decision (see ADR-002)

**Result Processing**:
- Converts Azure SDK `LogsTable` to `List[Dict[str, Any]]`
- Each row becomes a dictionary (column_name → value)
- Datetime objects preserved (not stringified)

**Error Scenarios**:
1. **Syntax Error**: AI fixes query syntax
2. **Schema Error**: AI adjusts column names
3. **Timeout**: Logged and returns empty results
4. **Authentication Error**: Propagated to caller (fatal)

---

### 2.3 Scanner Module (`src/scanner/`)

#### `PIMActivation` (pim_detector.py)

**Responsibility**: Data class representing a PIM activation event

```python
@dataclass
class PIMActivation:
    user_principal: str           # Email from InitiatedBy.user.userPrincipalName
    requestor: str                # Same as user_principal (for compatibility)
    activation_time: datetime     # When role was activated
    expiration_time: datetime     # When role expires
    is_self_authorized: bool      # True if user activated their own role
    reason: str                   # Justification from ResultDescription
    correlation_id: str           # Groups related events
```

**Data Source Mapping** (from AuditLogs table):
- `user_principal` ← `InitiatedBy.user.userPrincipalName`
- `activation_time` ← `TimeGenerated`
- `is_self_authorized` ← `AdditionalDetails[0].value`
- `reason` ← `ResultDescription`
- `correlation_id` ← `CorrelationId`

---

#### `PIMDetector` (pim_detector.py)

**Responsibility**: Scan AuditLogs for PIM activation events

```python
class PIMDetector:
    def __init__(self, query_executor: QueryExecutor)
    
    def scan_activations(
        self, 
        lookback_hours: int = 336  # 14 days default
    ) -> List[PIMActivation]
```

**Query Generation**:
```python
task_description = f"""
Query AuditLogs table for PIM activations in last {lookback_days} days.

Requirements:
1. Filter TimeGenerated >= ago({lookback_days}d)
2. Filter OperationName contains "PIM activation"
3. Extract tostring(InitiatedBy.user.userPrincipalName) as InitiatedByUser
4. Extract tostring(TargetResources[0].displayName) as TargetDisplayName
5. Extract tostring(ResultDescription) as ResultDescription
6. Include: TimeGenerated, OperationName, CorrelationId, InitiatedByUser, 
            TargetDisplayName, ResultDescription, Result
7. Order by TimeGenerated descending
"""
```

**Processing Logic**:
```
1. Execute AI-generated query
2. For each result row:
   a. Extract InitiatedByUser (primary email source)
   b. Extract TargetDisplayName (role name, not user)
   c. Extract ResultDescription (activation reason)
   d. Find expiration time (looks for matching deactivation event by CorrelationId)
   e. Create PIMActivation object
3. Deduplicate by CorrelationId
4. Return list of PIMActivation objects
```

**Expiration Time Logic** (`_find_expiration_time`):
- Searches for event with same `CorrelationId` where `OperationName` contains "expiration"
- If found, returns that event's `TimeGenerated`
- If not found, returns `activation_time + 8 hours` (default PIM duration)

**Key Fields**:
- `InitiatedByUser`: Email address from `InitiatedBy.user.userPrincipalName` (WHO activated)
- `TargetDisplayName`: Role name from `TargetResources[0].displayName` (WHAT role)
- `ResultDescription`: Reason like "Activated by user request"

---

### 2.4 Correlator Module (`src/correlator/`)

#### `UserActivity` (activity_tracker.py)

**Responsibility**: Data class representing an Azure resource activity

```python
@dataclass
class UserActivity:
    timestamp: datetime
    resource_group: str
    resource_provider: str
    resource_id: str
    status: str
    operation: str
```

---

#### `ActivityTracker` (activity_tracker.py)

**Responsibility**: Track user actions during PIM elevation windows

```python
class ActivityTracker:
    def __init__(self, query_executor: QueryExecutor)
    
    def get_user_activities(
        self, 
        activation: PIMActivation
    ) -> List[UserActivity]
```

**Query Generation**:
```python
task_description = f"""
Query AzureActivity table for actions by {activation.user_principal}
during elevation window.

Requirements:
1. Filter TimeGenerated >= ago(...) AND TimeGenerated <= ago(...)
   [Calculates relative time from activation_time to expiration_time]
2. Filter Caller == '{activation.user_principal}'
3. Include: TimeGenerated, ResourceGroup, ResourceProvider, ResourceId,
            OperationNameValue, ActivityStatusValue
4. Order by TimeGenerated ascending
"""
```

**Time Window Calculation**:
- Converts absolute timestamps to `ago()` relative times
- Example: If activation was 2 hours ago, queries `ago(2h)` to `ago(0h)`
- Ensures query stays within Log Analytics retention window

**Activity Filtering**:
- Excludes read-only operations (GET, LIST)
- Focuses on write operations (PUT, POST, DELETE, PATCH)
- Filters out noisy system activities

---

### 2.5 Agent Module (`src/agent/`)

#### `ChatInterface` (chat_interface.py)

**Responsibility**: Interactive CLI with conversation memory

```python
class ChatInterface:
    def __init__(self, settings: Settings)
    
    def run(self) -> None  # Main REPL loop
    
    def _handle_scan_command(self, command: str) -> None
    def _handle_user_query(self, query: str) -> None
    def _show_conversation_history(self) -> None
```

**State Management**:
```python
self.activations: List[PIMActivation] = []      # Last scan results
self.current_user: Optional[str] = None          # Currently focused user
self.conversation_history: List[Dict] = []       # Last 5 exchanges
```

**Conversation History Structure**:
```python
{
    "timestamp": datetime.now(),
    "query": "scan last 48 hours",
    "context": "Querying last 48 hours (2 days)",
    "result_count": 5
}
```

**Command Handling**:
| Command | Action |
|---------|--------|
| `scan` / `scan last 24 hours` | Call `PIMDetector.scan_activations()` |
| `activities for user@domain.com` | Call `ActivityTracker.get_user_activities()` |
| `history` | Show last 5 conversation exchanges |
| `exit` / `quit` | Exit program |
| Any other text | Natural language query (generic KQL generation) |

**Context Building** (`_build_query_context`):
```python
context = f"""
Conversation History (last {len(self.conversation_history)} exchanges):
{formatted_history}

IMPORTANT: If the user mentions a time range in a previous query,
assume that time range applies to follow-up questions unless
they specify a different time range.
"""
```

**Lazy Initialization**:
- All Azure clients initialized on first use (property pattern)
- Reduces startup time if user exits immediately
- Avoids unnecessary authentication calls

---

#### `BatchMode` (batch_mode.py)

**Responsibility**: Non-interactive automated scanning

```python
class BatchMode:
    def __init__(self, settings: Settings)
    
    def run(self) -> None  # Single execution flow
```

**Execution Flow**:
```
1. Scan for PIM activations (default 24 hours)
2. For each activation:
   a. Get user activities
   b. Format as markdown report
3. Print full report to stdout
4. Exit
```

**Output Format**:
```markdown
# PIM Activity Report
Generated: 2026-02-06 14:30:00

## Elevated Users (3 found)

### 1. john.doe@contoso.com
- Activated: 2026-02-06 10:00:00
- Expires: 2026-02-06 18:00:00
- Reason: Emergency production fix

#### Activities (5)
- [10:05:00] Created resource group 'rg-temp'
- [10:10:00] Deployed VM 'vm-repair'
...
```

**Use Case**: Scheduled reports, CI/CD pipelines, log aggregation

---

### 2.6 Report Module (`src/report/`)

#### `ReportFormatter` (formatter.py)

**Responsibility**: Format data structures as human-readable markdown

```python
class ReportFormatter:
    @staticmethod
    def format_activations(
        activations: List[PIMActivation]
    ) -> str
    
    @staticmethod
    def format_activities(
        activities: List[UserActivity]
    ) -> str
```

**Formatting Rules**:
- Timestamps: `YYYY-MM-DD HH:MM:SS` format
- Durations: "X hours ago" for recent events
- Empty lists: "No data found" messages
- Emoji indicators: 👤 (user), 🔐 (authorization), ⏰ (time)

---

## 3. Main Request Flows

### 3.1 PIM Scan Request

```
User Input: "scan last 48 hours"
│
├─ ChatInterface.run()
│   └─ _handle_scan_command("scan last 48 hours")
│       ├─ Parse timespan → 48 hours
│       ├─ PIMDetector.scan_activations(48)
│       │   ├─ Build task_description with ago(2d)
│       │   ├─ QueryExecutor.execute_generated_query(task)
│       │   │   ├─ QueryGenerator.generate_kusto_query(task)
│       │   │   │   └─ Azure OpenAI API call → KQL query
│       │   │   ├─ LogsQueryClient.query_workspace(query, timespan=None)
│       │   │   │   └─ Log Analytics API → Results
│       │   │   └─ Parse results → List[Dict]
│       │   └─ _process_activation_results(results)
│       │       └─ Return List[PIMActivation]
│       ├─ Store in self.activations
│       ├─ Add to conversation_history
│       └─ ReportFormatter.format_activations(activations)
└─ Display to user
```

**Critical Path**:
1. Natural language → Task description
2. Task description → AI → KQL query
3. KQL query → Log Analytics → Raw results
4. Raw results → Parsed objects → Formatted output

**Latency Breakdown** (typical):
- AI query generation: 1-3 seconds
- Log Analytics query: 0.5-5 seconds
- Result processing: <100ms
- Total: **2-8 seconds**

---

### 3.2 Activity Query Request

```
User Input: "what did user@domain.com do?"
│
├─ ChatInterface.run()
│   └─ _handle_user_query("what did user@domain.com do?")
│       ├─ Extract user email: user@domain.com
│       ├─ Find matching PIMActivation in self.activations
│       ├─ ActivityTracker.get_user_activities(activation)
│       │   ├─ Build task_description with time window
│       │   ├─ QueryExecutor.execute_generated_query(task)
│       │   │   └─ [Same AI + Log Analytics flow]
│       │   └─ _process_activity_results(results)
│       │       └─ Return List[UserActivity]
│       ├─ Add to conversation_history
│       └─ ReportFormatter.format_activities(activities)
└─ Display to user
```

**Dependency**: Requires previous scan (looks up activation in `self.activations`)

---

### 3.3 Generic Query Request

```
User Input: "show me all failed login attempts"
│
├─ ChatInterface.run()
│   └─ _handle_user_query("show me all failed login attempts")
│       ├─ Build context from conversation_history
│       ├─ QueryExecutor.execute_generated_query(
│       │     task_description="show me all failed login attempts",
│       │     context=conversation_context
│       │   )
│       │   └─ [Same AI + Log Analytics flow]
│       ├─ Add to conversation_history
│       └─ Format results as table
└─ Display to user
```

**Context Awareness**: Includes last 5 queries in context, preserving time ranges

---

## 4. Areas of Coupling

### 4.1 High Coupling (Intentional)

| Component A | Component B | Coupling Type | Reason |
|-------------|-------------|---------------|--------|
| `QueryExecutor` | `QueryGenerator` | Tight | Executor needs generator for retries |
| `PIMDetector` | `QueryExecutor` | Tight | Detector is query-focused component |
| `ActivityTracker` | `QueryExecutor` | Tight | Tracker is query-focused component |
| `ChatInterface` | All components | Orchestrator | UI layer coordinates all functionality |

### 4.2 Loose Coupling (By Design)

| Component A | Component B | Decoupling Method |
|-------------|-------------|-------------------|
| `ChatInterface` | Azure clients | Lazy initialization (properties) |
| `PIMDetector` | KQL syntax | AI generation (no hardcoded queries) |
| `Settings` | Azure services | Configuration injection |

### 4.3 External Dependencies (Risk Points)

**High Risk**:
1. **Azure OpenAI**: Single point of failure for query generation
   - Mitigation: Could fall back to hardcoded queries (not implemented)
   
2. **Log Analytics**: Data source unavailability stops all functionality
   - Mitigation: Graceful error messages, retry logic

**Medium Risk**:
1. **Azure Authentication**: Credential failures block startup
   - Mitigation: Clear error messages, multiple auth methods
   
2. **Python 3.11+**: Version dependency for type hints, dataclasses
   - Mitigation: Documented in requirements

---

## 5. Hotspots and Technical Debt

### 5.1 Performance Hotspots

| Location | Issue | Impact |
|----------|-------|--------|
| `QueryGenerator.generate_kusto_query()` | AI API call (1-3s latency) | Every query waits for AI |
| `QueryExecutor.execute_query()` | Synchronous, sequential | Cannot parallelize queries |
| `PIMDetector._find_expiration_time()` | O(n²) nested loop over results | Slow with many events |

**Technical Debt**:
- No query caching (regenerates every time)
- No query plan optimization
- No async/await for concurrent operations

---

### 5.2 Code Complexity Hotspots

| File | Method | Complexity | Issue |
|------|--------|------------|-------|
| `chat_interface.py` | `run()` | High | 150+ lines, command parsing + execution |
| `pim_detector.py` | `_process_activation_results()` | Medium | Nested loops, multiple field extractions |
| `query/generator.py` | `_build_system_prompt()` | Medium | Large embedded schemas (string literals) |

**Refactoring Opportunities**:
- Split `ChatInterface.run()` into command handlers
- Extract field parsing to helper methods
- Move schemas to JSON files

---

### 5.3 Error Handling Gaps

1. **Partial Results**: If 1 of 5 queries fails, entire operation returns empty
   - Should return partial results with warning
   
2. **Timeout Handling**: No explicit timeout configuration
   - Uses Azure SDK defaults (~60s)
   
3. **Rate Limiting**: No backoff for Azure API throttling
   - Could hit 429 errors under load

---

### 5.4 Testing Gaps

| Area | Test Coverage | Gap |
|------|---------------|-----|
| AI query generation | None | All mocked (no integration tests) |
| Azure authentication | None | Uses real credentials in manual tests |
| Error retry logic | Partial | Happy path only |
| Conversation history | None | No tests for context building |

**Technical Debt**:
- Need integration tests with real Azure services (separate test environment)
- Need error injection tests (network failures, auth errors)
- Need load/stress tests (query latency under volume)

---

### 5.5 Configuration Management

**Current State**: `.env` file with manual editing

**Issues**:
- No validation until runtime
- No schema/type checking
- No secrets management integration (Azure Key Vault)

**Future Enhancement**:
- JSON schema for `.env` validation
- Azure Key Vault integration for secrets
- Configuration hot-reload (no restart required)

---

## 6. Data Models

### 6.1 Core Domain Objects

```python
# PIM Activation (src/scanner/pim_detector.py)
@dataclass
class PIMActivation:
    user_principal: str         # john.doe@contoso.com
    requestor: str              # Same as user_principal
    activation_time: datetime   # 2026-02-06 10:00:00
    expiration_time: datetime   # 2026-02-06 18:00:00
    is_self_authorized: bool    # True
    reason: str                 # "Emergency production fix"
    correlation_id: str         # GUID linking events

# User Activity (src/correlator/activity_tracker.py)
@dataclass
class UserActivity:
    timestamp: datetime         # 2026-02-06 10:05:00
    resource_group: str         # "rg-production"
    resource_provider: str      # "Microsoft.Compute"
    resource_id: str            # "/subscriptions/.../vm-web-01"
    status: str                 # "Succeeded"
    operation: str              # "Create or Update Virtual Machine"
```

### 6.2 Configuration Objects

```python
# Settings (src/config/settings.py)
@dataclass
class Settings:
    azure_openai_endpoint: str           # "https://myopenai.openai.azure.com"
    log_analytics_workspace_id: str      # "1c638e52-d119-4550-86c0-20f810450c90"
    azure_openai_deployment: str = "gpt-4"
    log_level: str = "INFO"
```

### 6.3 Query Result Format

```python
# Raw query results (from LogsQueryClient)
List[Dict[str, Any]] = [
    {
        "TimeGenerated": datetime(2026, 2, 6, 10, 0, 0),
        "OperationName": "Add member to role completed (PIM activation)",
        "InitiatedByUser": "john.doe@contoso.com",
        "TargetDisplayName": "Contributor",
        "CorrelationId": "abc123...",
        "ResultDescription": "Activated by user request",
        "Result": "success"
    },
    # ... more rows
]
```

---

## 7. Logging Strategy

### 7.1 Log Levels

| Level | Usage | Example |
|-------|-------|---------|
| **DEBUG** | Detailed query text, row-by-row processing | `"Processing row: CorrelationId=abc123"` |
| **INFO** | Query execution, result counts, commands | `"Scanning for PIM activations in last 24 hours"` |
| **WARNING** | Missing fields, fallback behavior | `"InitiatedByUser missing, using fallback"` |
| **ERROR** | Query failures, authentication errors | `"Query execution failed after 3 retries"` |
| **CRITICAL** | System-level failures | (Not currently used) |

### 7.2 Key Log Points

| Component | Log Message | Level |
|-----------|-------------|-------|
| `QueryGenerator` | `"Generating Kusto query for: {task}"` | INFO |
| `QueryExecutor` | `"Query returned {count} results"` | INFO |
| `QueryExecutor` | `"Query failed (attempt {n}/3): {error}"` | WARNING |
| `PIMDetector` | `"Found {count} PIM activation(s)"` | INFO |
| `ActivityTracker` | `"Found {count} activities for {user}"` | INFO |

---

## 8. Dependencies Between Modules

```
main.py
  ├─→ src/config/settings.py (load configuration)
  └─→ src/agent/chat_interface.py OR batch_mode.py
       ├─→ src/config/auth.py (Azure clients)
       ├─→ src/scanner/pim_detector.py
       │    └─→ src/query/executor.py
       │         └─→ src/query/generator.py
       │              └─→ Azure OpenAI (external)
       ├─→ src/correlator/activity_tracker.py
       │    └─→ src/query/executor.py (shared)
       └─→ src/report/formatter.py (stateless utility)
```

**Dependency Inversion**:
- `QueryExecutor` depends on `QueryGenerator` interface
- `PIMDetector` depends on `QueryExecutor` interface
- `ActivityTracker` depends on `QueryExecutor` interface
- All depend on abstractions, not concrete Azure SDK types

---

## 9. Test Structure

### 9.1 Test Organization

```
tests/
├── conftest.py              # Shared fixtures
│   ├── mock_settings()      # Settings with test values
│   ├── mock_openai_client() # Mocked Azure OpenAI
│   └── mock_logs_client()   # Mocked Log Analytics
│
├── test_config.py (8 tests)
│   ├── test_load_settings_success()
│   ├── test_load_settings_missing_required()
│   └── test_validate_settings_*()
│
├── test_pim_detector.py (6 tests)
│   ├── test_scan_activations_success()
│   ├── test_find_expiration_time()
│   └── test_process_activation_results()
│
└── test_formatter.py (9 tests)
    ├── test_format_activations_empty()
    ├── test_format_activities_with_data()
    └── test_table_formatting()
```

### 9.2 Test Mocking Strategy

**What's Mocked**:
- Azure OpenAI responses (hardcoded KQL queries)
- Log Analytics query results (sample JSON data)
- Azure authentication (returns fake credential)

**What's Real**:
- Settings loading and validation
- Query result parsing
- Report formatting
- Data class construction

**No Integration Tests**: All tests run without Azure credentials

---

## 10. Build and Deployment

### 10.1 Build Process

```bash
# 1. Setup virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.template .env
# Edit .env with Azure resource details

# 4. Run tests
pytest tests/ -v

# 5. Run application
python main.py
```

**No compilation required** (Python interpreted)

### 10.2 Packaging Options

**Option 1: Direct Python Execution** (current)
```bash
python main.py --mode batch
```

**Option 2: Package as Module**
```bash
python -m pip install .
pim-foundry --mode batch
```

**Option 3: Containerization** (future)
```dockerfile
FROM python:3.11-slim
COPY . /app
RUN pip install -r requirements.txt
CMD ["python", "main.py", "--mode", "batch"]
```

---

## 11. Known Code Issues

### 11.1 InitiatedBy Field Extraction

**Issue**: AuditLogs table has complex nested JSON structure for `InitiatedBy` field

**Current Approach**:
```python
# Query generates:
# | extend InitiatedByUser = tostring(InitiatedBy.user.userPrincipalName)

# Code extracts:
user_principal = row.get("InitiatedByUser", "").strip()
```

**Fragility**: If Azure changes AuditLogs schema, query generation may break

**Mitigation**: AI can adapt to schema changes by regenerating queries

---

### 11.2 Conversation History Synchronization

**Issue**: `conversation_history` stored in memory only (lost on restart)

**Current Limit**: Last 5 exchanges only

**Missing Features**:
- Persistent storage (database)
- Conversation summarization
- Multi-session support

---

### 11.3 Error Recovery

**Issue**: Query retry logic assumes all failures are fixable by AI

**Not Covered**:
- Network timeouts (no backoff)
- Rate limiting (429 errors)
- Partial results (all-or-nothing)

**Future Enhancement**: Implement exponential backoff, partial result handling

---

## 12. Extension Points

### 12.1 Adding New Query Types

```python
# 1. Create new class in appropriate module
class NewDetector:
    def __init__(self, query_executor: QueryExecutor)
    
    def scan_events(self) -> List[NewDataClass]:
        task_description = "Query XYZ table for events..."
        results = self.executor.execute_generated_query(task_description)
        return self._process_results(results)

# 2. Add command handler in ChatInterface
def _handle_new_command(self, command: str):
    detector = NewDetector(self.executor)
    events = detector.scan_events()
    print(self.formatter.format_events(events))
```

**No changes required in query generation** (AI adapts automatically)

---

### 12.2 Adding New Output Formats

```python
# Add method to ReportFormatter
@staticmethod
def format_as_json(data: List[Any]) -> str:
    return json.dumps([asdict(item) for item in data], indent=2)

@staticmethod
def format_as_csv(data: List[Any]) -> str:
    # Use csv module to format
    pass
```

---

### 12.3 Adding Authentication Methods

```python
# Extend AzureAuthenticator
class AzureAuthenticator:
    def __init__(self, settings: Settings, credential_override=None):
        self._credential_override = credential_override
    
    @property
    def credential(self):
        if self._credential_override:
            return self._credential_override
        return DefaultAzureCredential()  # Existing logic
```

---

**Document Owner**: Development Team  
**Last Updated**: February 6, 2026  
**Next Review**: Upon code structure changes
