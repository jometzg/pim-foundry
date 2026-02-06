# Documentation Index
## Azure PIM Activity Audit Agent

**Last Updated**: February 6, 2026

---

## 📚 Documentation Overview

This directory contains comprehensive documentation for the Azure PIM Activity Audit Agent. All documents reflect the **current system as implemented** (not future design).

---

## 🗂️ Document Structure

### 1. **High-Level Design (HLD)**
📄 [`HLD.md`](HLD.md)

**Audience**: Architects, Technical Leads, Product Managers

**Contents**:
- System overview and purpose
- Component architecture and modules
- Data stores and external dependencies (Azure OpenAI, Log Analytics)
- Runtime assumptions and deployment models
- Key architectural decisions summary
- Data flow diagrams
- Security and operational characteristics

**When to Read**:
- Understanding overall system design
- Onboarding new team members
- Architecture reviews
- Planning system integrations

---

### 2. **Low-Level Design (LLD)**
📄 [`LLD.md`](LLD.md)

**Audience**: Developers, Code Reviewers

**Contents**:
- Directory structure and module layout
- Core classes and their responsibilities
- Key methods and interfaces
- Request flows (PIM scan, activity tracking)
- Data models and schemas
- Areas of coupling and dependencies
- Code complexity hotspots
- Testing structure and mocking strategy

**When to Read**:
- Writing or modifying code
- Understanding implementation details
- Code reviews
- Debugging issues
- Adding new features

---

### 3. **Architecture Decision Records (ADRs)**
📁 [`ADR/`](ADR/)

**Audience**: All technical team members

**Documents**:
- **[ADR-001: AI-Generated Queries](ADR/ADR-001-ai-generated-queries.md)**
  - Decision to use Azure OpenAI for dynamic KQL generation
  - No hardcoded queries in codebase
  - Self-correcting capability
  
- **[ADR-002: Time Filtering in Queries](ADR/ADR-002-time-filtering-in-queries.md)**
  - All time filters use `ago()` in KQL queries
  - API `timespan` parameter always `None`
  - Rationale and implementation details
  
- **[ADR-003: Query Retry with AI Correction](ADR/ADR-003-query-retry-with-ai-correction.md)**
  - Automatic retry up to 3 attempts
  - AI analyzes errors and generates fixes
  - Fail-safe behavior (return empty results after 3 failures)
  
- **[ADR-004: Conversation History](ADR/ADR-004-conversation-history.md)**
  - In-memory storage of last 5 exchanges
  - Context-aware query generation
  - Time range preservation across queries

**When to Read**:
- Understanding "why" behind design choices
- Evaluating alternative approaches
- Making new architectural decisions
- Reviewing implications of changes

---

### 4. **Runbook**
📄 [`Runbook.md`](Runbook.md)

**Audience**: Operators, SREs, On-call Engineers, Developers

**Contents**:
- Quick start guide (5-minute setup)
- Build and run instructions
- Common commands and usage examples
- Configuration reference
- Testing procedures
- Troubleshooting guide with common errors
- Known issues and technical debt
- Operational notes (monitoring, alerting, backups)

**When to Read**:
- Setting up development environment
- Running the application
- Troubleshooting errors
- Operational tasks
- On-call incidents

---

## 🎯 Quick Navigation by Use Case

### "I'm new to the project"
1. Start with [HLD.md](HLD.md) - System Overview (Section 1-2)
2. Read [Runbook.md](Runbook.md) - Quick Start (Section 1)
3. Browse [ADR-001](ADR/ADR-001-ai-generated-queries.md) - Core design principle

### "I need to modify code"
1. Review [LLD.md](LLD.md) - Module Structure (Section 1-2)
2. Find relevant class in LLD - Core Classes (Section 2)
3. Check [ADRs](ADR/) for related design decisions
4. Review [Runbook.md](Runbook.md) - Testing (Section 5)

### "I'm troubleshooting an issue"
1. Start with [Runbook.md](Runbook.md) - Troubleshooting (Section 6)
2. Check [Runbook.md](Runbook.md) - Known Issues (Section 7)
3. Review [LLD.md](LLD.md) - Request Flows (Section 3)
4. Enable debug logging per Runbook instructions

### "I'm planning a new feature"
1. Review [HLD.md](HLD.md) - Architecture (Section 2)
2. Check [ADRs](ADR/) for related decisions
3. Review [LLD.md](LLD.md) - Extension Points (Section 12)
4. Consider impact on [LLD.md](LLD.md) - Coupling (Section 4)

### "I'm doing architecture review"
1. Read [HLD.md](HLD.md) - Complete document
2. Review all [ADRs](ADR/) - Understand key decisions
3. Check [LLD.md](LLD.md) - Hotspots and Tech Debt (Section 5)
4. Review [HLD.md](HLD.md) - Known Limitations (Section 10)

---

## 📊 Documentation Maintenance

### When to Update

| Trigger | Documents to Update |
|---------|---------------------|
| **New feature added** | LLD (modules), HLD (components), Runbook (commands) |
| **Architecture decision** | Create new ADR, update HLD |
| **Bug fix or workaround** | Runbook (troubleshooting, known issues) |
| **Configuration change** | Runbook (configuration section) |
| **Performance tuning** | Runbook (operational notes), LLD (hotspots) |
| **Dependency update** | Runbook (building section), HLD (dependencies) |
| **Code refactoring** | LLD (class structure), HLD (if components change) |

### Documentation Review Schedule

- **Quarterly**: Review all ADRs for relevance
- **After major releases**: Update HLD and LLD
- **Monthly**: Update Runbook known issues
- **As needed**: Update troubleshooting guide

---

## 🔗 Related Documentation

### In Repository Root

- **[README.md](../README.md)** - User-facing guide
  - Features and capabilities
  - Installation instructions
  - Usage examples
  - Contributing guidelines

- **[ARCHITECTURE.md](../ARCHITECTURE.md)** - Detailed technical design
  - Component descriptions
  - AI query generation flow
  - Error handling strategies

- **[QUICKSTART.md](../QUICKSTART.md)** - Fast setup guide
  - Minimal setup steps
  - First query example

- **[TIMESPAN_ARCHITECTURE_UPDATE.md](../TIMESPAN_ARCHITECTURE_UPDATE.md)**
  - Detailed explanation of time filtering approach
  - Migration notes from old approach

- **[CONVERSATION_HISTORY.md](../CONVERSATION_HISTORY.md)**
  - Conversation context management
  - Implementation details

### External References

- **Azure Documentation**: [Log Analytics Query API](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/overview)
- **Azure OpenAI**: [Chat Completions API](https://learn.microsoft.com/en-us/azure/ai-services/openai/reference)
- **Kusto Query Language**: [KQL Reference](https://learn.microsoft.com/en-us/azure/data-explorer/kusto/query/)

---

## 📝 Document Conventions

### Status Labels

- ✅ **Resolved/Implemented** - Issue fixed, feature complete
- ⚠️ **Known Limitation** - By design, not planned to fix
- 🔄 **In Progress** - Currently being worked on
- 📌 **Planned** - Scheduled for future implementation

### Code Examples

All code examples use:
- Python 3.11+ syntax
- Type hints where applicable
- Descriptive variable names
- Comments for clarity

### Versioning

Documents are versioned with the code:
- **Version 1.0**: Initial documentation (February 2026)
- **Date**: Last update date in header
- **Status**: Current/Draft/Deprecated

---

## 🤝 Contributing to Documentation

### Guidelines

1. **Accuracy First**: Document what exists, not what's planned
2. **Keep Examples Current**: Test code snippets before committing
3. **Link Between Docs**: Cross-reference related sections
4. **Use Diagrams**: Visual aids improve understanding
5. **Update Index**: Add new documents to this README

### Document Templates

When creating new ADRs, use this structure:
```markdown
# ADR-XXX: Decision Title

**Date**: YYYY-MM-DD
**Status**: Accepted/Proposed/Deprecated

## Context
[What problem are we solving?]

## Decision
[What did we decide?]

## Rationale
[Why did we decide this?]

## Consequences
[What are the implications?]

## Alternatives Considered
[What else did we evaluate?]
```

---

## 📞 Contact

- **Documentation Owner**: Development Team
- **Last Review**: February 6, 2026
- **Next Review**: May 6, 2026 (quarterly)

For documentation issues or suggestions:
- Create GitHub issue with label `documentation`
- Discuss in team meetings
- Propose changes via pull request

---

**Note**: This documentation reflects the system **as implemented**. Proposed future enhancements are noted but not documented as if they exist.
