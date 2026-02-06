# Azure PIM Activity Audit Agent

An intelligent monitoring tool that scans Azure Log Analytics for Privileged Identity Management (PIM) activations and correlates user activity during elevation periods using Azure AI Foundry.

## Features

- 🔍 **PIM Activation Detection**: Automatically scans Azure Log Analytics for privilege elevations
- 🤖 **AI-Powered Query Generation**: Uses Azure OpenAI to dynamically generate Kusto queries
- 🔄 **Self-Correcting Queries**: Automatically fixes failed queries with AI assistance
- 💬 **Interactive Chat Interface**: Natural language querying with context awareness
- 📊 **Activity Correlation**: Tracks all Azure resource changes during elevation periods
- 📝 **Markdown Reports**: Generates detailed reports of PIM activity
- 🔐 **Secure Authentication**: Uses Azure DefaultAzureCredential (managed identity, Azure CLI)
- ⚡ **Batch Mode**: Non-interactive mode for automated monitoring

## Prerequisites

- Python 3.11 or higher
- Azure OpenAI service with GPT-4 deployment
- Log Analytics workspace with AuditLogs and AzureActivity tables
- Azure CLI (for local development)

### Required RBAC Roles

- **Cognitive Services OpenAI User** on Azure OpenAI resource
- **Log Analytics Reader** on Log Analytics workspace

## Quick Start

### 1. Clone and Setup

```bash
cd pim-foundry
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.template .env
# Edit .env with your Azure resource details
```

Required variables:
- `AZURE_OPENAI_ENDPOINT`: Your Azure OpenAI endpoint URL
- `LOG_ANALYTICS_WORKSPACE_ID`: Your Log Analytics workspace GUID

### 3. Run the Agent

**Interactive Mode** (default):
```bash
python main.py
```

**Batch Mode** (automated scanning):
```bash
python main.py --mode batch
```

## Usage Examples

### Interactive Chat Mode

```
🤖 PIM Activity Audit Agent
Type 'scan' to detect PIM activations, ask questions, or 'exit' to quit.

> scan
📊 Scanning for PIM activations in last 24 hours...

Found 2 elevated users:
1. john.doe@contoso.com (activated 2 hours ago)
2. jane.smith@contoso.com (activated 5 hours ago)

> What did john.doe@contoso.com do?
📋 Activities for john.doe@contoso.com during elevation:

[2026-02-05 10:30:15] Created resource group 'rg-production'
[2026-02-05 10:35:22] Deployed App Service 'app-web-prod'
[2026-02-05 11:15:08] Modified Network Security Group rules

> exit
👋 Goodbye!
```

### Batch Mode

```bash
python main.py --mode batch
```

Output includes:
- List of all PIM activations in last 24 hours
- Complete activity timeline for each elevated user
- Markdown-formatted report suitable for logging/alerting

## Architecture

```
src/
├── agent/          # AI Foundry agent core & chat interface
├── query/          # Query generation & self-correction
├── scanner/        # PIM activation detection
├── correlator/     # Activity correlation
├── report/         # Report generation
└── config/         # Configuration & authentication
```

## Development

### Run Tests

```bash
pytest tests/ -v
pytest tests/ --cov=src --cov-report=html
```

### Project Structure

See [PLAN.md](PLAN.md) for detailed implementation plan.

## Security Best Practices

- Never commit `.env` files
- Use Azure Managed Identity in production
- Follow principle of least privilege for RBAC
- Rotate credentials regularly
- Review audit logs for agent activity

## Troubleshooting

### Authentication Errors

Ensure you're logged in with Azure CLI:
```bash
az login
az account show
```

### Missing RBAC Permissions

Verify you have required roles:
```bash
# Check OpenAI access
az role assignment list --scope /subscriptions/{sub-id}/resourceGroups/{rg}/providers/Microsoft.CognitiveServices/accounts/{openai-name}

# Check Log Analytics access
az role assignment list --scope /subscriptions/{sub-id}/resourceGroups/{rg}/providers/Microsoft.OperationalInsights/workspaces/{workspace-name}
```

### Query Generation Failures

- Check Azure OpenAI deployment name in `.env`
- Verify OpenAI endpoint URL is correct
- Review logs for detailed error messages

## License

MIT License - See LICENSE file for details

## Contributing

Contributions welcome! Please see CONTRIBUTING.md for guidelines.
