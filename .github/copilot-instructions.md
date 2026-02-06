# PIM Foundry - Copilot Agent Instructions

## Repository Overview
**Azure PIM Activity Audit Agent** - An intelligent monitoring tool that uses Azure OpenAI to dynamically generate Kusto queries for scanning Azure Log Analytics, detecting Privileged Identity Management (PIM) activations, and correlating user activity during elevation periods.

**Size**: ~2,500 lines of Python code | **Type**: Python CLI Application | **Runtime**: Python 3.11+ | **Frameworks**: Azure SDK, OpenAI, pytest

## Critical Architecture Principle
**⚠️ DO NOT USE HARDCODED QUERIES**: This agent uses Azure OpenAI (GPT-4) to **dynamically generate** Kusto queries from natural language prompts. Never add hardcoded KQL queries - always use the `QueryGenerator` to create queries from task descriptions. Time filters MUST be in the query using `ago()`, NOT in the API `timespan` parameter (always pass `timespan=None`).

For queries to AuditLogs bear in mind:
1. Always include time filters using `ago()` function (e.g., `where TimeGenerated >= ago(14d)`)
2. The user who initiates the PIM activation is in the `InitiatedBy` field, which is a JSON object. To extract the userPrincipalName, use `extend InitiatedByUser = tostring(InitiatedBy.user.userPrincipalName)`. This allows the agent to display the email instead of the full JSON.
3. The ResultDescription field contains the reason for activation (e.g., "Activated by user request", "Activated by eligible assignment", "Activated by rule"). This can be used to filter or categorize activations in the report.
4. Target resources are in the `TargetResources` array. Look for an item in the array that has a field "id" and the value containing "subscriptions" to identify the resource being elevated.


## Environment Setup (REQUIRED STEPS - Run in Order)

### 1. Python Environment (Windows)
```powershell
# Verify Python 3.11+
python --version  # Must be 3.11 or higher

# Create virtual environment (if not exists)
python -m venv venv

# Activate virtual environment - ALWAYS REQUIRED before any other commands
venv\Scripts\activate

# Install dependencies - ALWAYS run this after activating venv
pip install -r requirements.txt
```

**Linux/macOS**:
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configuration (.env file)
```bash
# Copy template
cp .env.template .env

# Edit .env with:
# - AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
# - LOG_ANALYTICS_WORKSPACE_ID=<workspace-guid>
# - AZURE_OPENAI_DEPLOYMENT=gpt-4 (optional)
# - LOG_LEVEL=INFO (optional)
```

**⚠️ .env is gitignored** - Never commit credentials. Use DefaultAzureCredential (Azure CLI, Managed Identity).

## Build & Test Commands (Validated Working Order)

### Run Tests (23 tests, ~1-2 seconds)
```bash
# Basic run - ALWAYS works
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html

# Collect only (verify tests found)
pytest tests/ --collect-only
```

**Expected output**: `23 tests collected`, all should pass. If any fail, check if `.env` is configured (though tests use mocks).

### Run Application
```bash
# Interactive chat mode (default) - requires Azure credentials
python main.py

# Batch mode (automated scanning)
python main.py --mode batch

# Help
python main.py --help
```

**Note**: Running requires Azure authentication (Azure CLI `az login` or managed identity).

### Code Quality (No linters configured yet)
**Currently no pylint/flake8/black configuration** - if adding, create `.pylintrc` or `pyproject.toml` lint config.

## Project Structure (Key Paths)

```
pim-foundry/
├── main.py                  # Entry point (CLI argument parsing, mode selection)
├── .env.template            # Configuration template
├── requirements.txt         # Dependencies (Azure SDK, OpenAI, pytest)
├── pyproject.toml          # Project metadata, pytest config
├── pytest.ini              # Test configuration
├── src/                    # Source code (add to PYTHONPATH)
│   ├── config/             # Configuration & authentication
│   │   ├── settings.py     # Settings dataclass, env var loading
│   │   └── auth.py         # Azure authentication (DefaultAzureCredential)
│   ├── query/              # AI-powered query generation
│   │   ├── generator.py    # OpenAI query generation (embeds table schemas)
│   │   └── executor.py     # Query execution with self-correction (3 retries)
│   ├── scanner/            # PIM detection
│   │   └── pim_detector.py # Scans AuditLogs for PIM activations
│   ├── correlator/         # Activity tracking
│   │   └── activity_tracker.py # Tracks AzureActivity during PIM elevation
│   ├── agent/              # User interfaces
│   │   ├── chat_interface.py # Interactive chat mode with conversation history
│   │   └── batch_mode.py      # Non-interactive batch scanning
│   └── report/             # Output formatting
│       └── formatter.py    # Markdown report generation
└── tests/                  # Unit tests (mocked Azure services)
    ├── conftest.py         # Pytest fixtures (mock settings, clients)
    ├── test_config.py      # Settings & validation tests
    ├── test_formatter.py   # Report formatting tests
    └── test_pim_detector.py # PIM detection logic tests
```

### Configuration Files
- `requirements.txt`: Dependencies (use this for `pip install`)
- `pyproject.toml`: Project metadata, pytest settings (lines 40-50)
- `pytest.ini`: Test config (testpaths, markers)
- `.env.template`: Configuration template (copy to `.env`)
- `.gitignore`: Python standard + `.env`, `venv/`, `.vscode/`

## How Code Works (AI Query Generation)

### Query Generation Flow
1. **Natural Language Task** → `QueryGenerator.generate_kusto_query(task_description)`
2. **AI Generates KQL** → Uses GPT-4 with embedded table schemas (AuditLogs, AzureActivity)
3. **Execute Query** → `QueryExecutor.execute_query(query, timespan=None)`
4. **If Error** → AI analyzes error, generates fix, retries (up to 3 attempts)
5. **Return Results** → List of dictionaries (one per row)

### Key Classes & Methods
- `QueryGenerator(openai_client, deployment)`: Generates Kusto queries from natural language
  - `.generate_kusto_query(task_description, context)`: Main generation method
  - `.fix_query(broken_query, error_message)`: AI-powered query fixing
- `QueryExecutor(logs_client, query_generator, workspace_id)`: Executes queries with retry
  - `.execute_query(query, timespan=None)`: Execute specific query (timespan MUST be None)
  - `.execute_generated_query(task_description, timespan=None, context)`: Generate & execute
- `PIMDetector(query_executor)`: Scans for PIM activations
  - `.scan_activations(lookback_hours=336)`: Returns List[PIMActivation] (14 days default)
- `ActivityTracker(query_executor)`: Tracks user activities
  - `.get_user_activities(activation)`: Returns List[UserActivity] during elevation window
- `ChatInterface(settings)`: Interactive CLI with conversation history (last 5 stored)
  - Remembers time ranges across queries (context-aware)

## Making Code Changes

### When Adding Features
1. **DO NOT hardcode queries** - use `QueryGenerator` with task descriptions
2. **Time filters in queries** - use `ago(14d)` in task description, NOT `timespan` parameter
3. **Add tests** - Create `test_<module>.py` in `tests/` with mocked Azure services
4. **Update docs** - Modify relevant `.md` files (ARCHITECTURE.md, README.md)

### When Modifying Queries
1. Update task description in natural language (not KQL directly)
2. Example: "Query AuditLogs for PIM activations in last 10 days where Result == 'success'"
3. AI generates: `AuditLogs | where TimeGenerated >= ago(10d) | where OperationName contains "PIM" ...`

### Common Patterns
```python
# Generate and execute query
task = "Find all PIM activations in last 7 days"
results = executor.execute_generated_query(task_description=task)

# Extract userPrincipalName from InitiatedBy (JSON field)
# Task description: "Extract InitiatedBy.user.userPrincipalName as InitiatedByUser"
# AI generates: | extend InitiatedByUser = tostring(InitiatedBy.user.userPrincipalName)

# Time filtering (ALWAYS in query, never in API parameter)
# Task: "Query events from last 10 days" → AI generates: | where TimeGenerated >= ago(10d)
```

## Testing

### Test Structure
- All tests use mocked Azure services (no real API calls)
- Fixtures in `conftest.py`: mock_settings, mock_openai_client, mock_logs_client
- Run tests: `pytest tests/ -v` (takes 1-2 seconds)
- Coverage: `pytest tests/ --cov=src --cov-report=html`

### Test Files
- `test_config.py`: Settings loading, validation (8 tests)
- `test_formatter.py`: Report generation, table formatting (9 tests)
- `test_pim_detector.py`: PIM detection logic, expiration handling (6 tests)

**All 23 tests must pass** before committing changes.

## Common Issues & Solutions

### Issue: Import errors when running
**Solution**: Ensure virtual environment is activated (`venv\Scripts\activate`) and `pip install -r requirements.txt` was run.

### Issue: Tests fail with Azure auth errors
**Solution**: Tests should use mocks (check `conftest.py`). Real Azure credentials NOT needed for tests.

### Issue: No results from queries
**Solution**: Check that time filters use `ago()` in the query itself, not the `timespan` API parameter. See `TIMESPAN_ARCHITECTURE_UPDATE.md`.

### Issue: `InitiatedBy` shows full JSON instead of email
**Solution**: Task description should extract: `"Extract InitiatedBy.user.userPrincipalName as InitiatedByUser"`. Display code in `chat_interface.py` also handles this automatically (line 440+).

## Validation Before PR

1. **Tests pass**: `pytest tests/ -v` (23/23 passing)
2. **Code runs**: `python main.py --help` (verify imports work)
3. **No credentials committed**: Check `.env` not in git (`git status`)
4. **Documentation updated**: Update relevant `.md` files if architecture changed

## Key Documentation Files
- `README.md`: User guide, quick start, usage examples
- `ARCHITECTURE.md`: Detailed design, AI query generation flow, component descriptions
- `TIMESPAN_ARCHITECTURE_UPDATE.md`: How time filtering works (in queries, not API)
- `CONVERSATION_HISTORY.md`: Chat interface context management
- `QUICKSTART.md`: Fast setup guide for new users

## Mermaid Diagram - System Architecture

```mermaid
graph TB
    User[User] -->|CLI Commands| Main[main.py<br/>Entry Point]
    Main -->|chat mode| Chat[ChatInterface<br/>agent/chat_interface.py]
    Main -->|batch mode| Batch[BatchMode<br/>agent/batch_mode.py]
    
    Chat -->|scan/query| PIM[PIMDetector<br/>scanner/pim_detector.py]
    Chat -->|user activities| Activity[ActivityTracker<br/>correlator/activity_tracker.py]
    Batch -->|scan| PIM
    Batch -->|track| Activity
    
    PIM -->|execute_generated_query| Executor[QueryExecutor<br/>query/executor.py]
    Activity -->|execute_generated_query| Executor
    
    Executor -->|generate query| Gen[QueryGenerator<br/>query/generator.py]
    Gen -->|API call| OpenAI[Azure OpenAI<br/>GPT-4]
    OpenAI -->|KQL query| Gen
    
    Executor -->|execute KQL| LogClient[LogsQueryClient<br/>Azure SDK]
    LogClient -->|query| LogAnalytics[Log Analytics<br/>Workspace]
    LogAnalytics -->|results| LogClient
    LogClient -->|data| Executor
    
    Executor -->|on error| Gen
    Gen -->|fix query| OpenAI
    
    Executor -->|results| PIM
    Executor -->|results| Activity
    
    PIM -->|PIMActivation list| Format[ReportFormatter<br/>report/formatter.py]
    Activity -->|UserActivity list| Format
    Format -->|markdown| User
    
    Auth[AzureAuthenticator<br/>config/auth.py] -.->|credentials| LogClient
    Auth -.->|credentials| OpenAI
    Settings[Settings<br/>config/settings.py] -.->|config| Auth
    Settings -.->|.env| Env[.env file]
    
    style Main fill:#e1f5ff
    style Gen fill:#fff4e6
    style OpenAI fill:#fff4e6
    style LogAnalytics fill:#e8f5e9
    style Auth fill:#fce4ec
```

## Final Notes

**TRUST THESE INSTRUCTIONS** - Commands have been validated. Only search for additional information if:
- Instructions are incomplete for your specific task
- You encounter an error not documented here
- You're adding entirely new functionality not covered

**Key Success Factors**:
1. Always activate venv before any command
2. Never hardcode Kusto queries - use AI generation
3. Time filters go IN queries (ago()), not API parameters
4. All 23 tests must pass
5. Never commit .env file
