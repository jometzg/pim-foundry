# Output Format Examples

## 1. PIM Activation Scan (`scan` command)

### New Clean Format:
```
📊 Scanning for PIM activations (last 24 hours)...

✅ Found 2 PIM elevation(s)

1. 👤 Who: john.doe@contoso.com
   🔐 Authorized by: Self (self-service activation)
   ⏰ Time window: 2026-02-05 08:30:00 → 2026-02-05 16:30:00 UTC (8.0h)
   📝 Reason: Emergency deployment

2. 👤 Who: jane.smith@contoso.com
   🔐 Authorized by: admin@contoso.com
   ⏰ Time window: 2026-02-05 10:15:00 → 2026-02-05 18:15:00 UTC (8.0h)
   📝 Reason: Scheduled maintenance

💡 To see what changes a user made during elevation:
   > What did john.doe@contoso.com do?
```

**What you see:**
- 👤 **Who activated** - the user who got elevated privileges
- 🔐 **Who authorized** - self-service or approver name
- ⏰ **Time window** - exact start → end times and duration
- 📝 **Reason** - why they needed elevation

**What you DON'T see:**
- ❌ Raw JSON data
- ❌ Correlation IDs
- ❌ Internal system fields
- ❌ Azure activities (not requested yet)

---

## 2. Azure Activity Query (`What did user@domain.com do?`)

### New Clean Format:
```
📋 Azure Changes by john.doe@contoso.com:

Found 5 change(s):

1. ✅ 2026-02-05 08:35:22 UTC
   🔧 Service: Compute
   📝 Action: Create or Update Virtual Machine
   📦 Resource: prod-vm-01
   📂 Resource Group: production-rg

2. ✅ 2026-02-05 09:12:45 UTC
   🔧 Service: Network
   📝 Action: Create or Update Network Security Group Rule
   📦 Resource: prod-nsg-01
   📂 Resource Group: production-rg

3. ❌ 2026-02-05 10:05:33 UTC
   🔧 Service: Storage
   📝 Action: Delete Storage Account
   📦 Resource: tempstorageacct
   📂 Resource Group: temp-rg

4. ✅ 2026-02-05 11:22:18 UTC
   🔧 Service: KeyVault
   📝 Action: Create or Update Secret
   📦 Resource: prod-kv-01
   📂 Resource Group: security-rg

5. ✅ 2026-02-05 14:45:09 UTC
   🔧 Service: Sql
   📝 Action: Create or Update Firewall Rule
   📦 Resource: prod-sqlserver
   📂 Resource Group: database-rg
```

**What you see:**
- ✅/❌ **Status** - success or failure at a glance
- ⏰ **When** - precise timestamp of each change
- 🔧 **Service** - which Azure service (Compute, Storage, Network, etc.)
- 📝 **Action** - what operation was performed
- 📦 **Resource** - specific resource name
- 📂 **Resource Group** - where the resource lives

**What you DON'T see:**
- ❌ Full Azure resource IDs
- ❌ Subscription IDs
- ❌ Raw JSON properties
- ❌ Internal correlation data

---

## 3. Generic Query Results

### For Azure Activity Queries:
```
Found 15 result(s):

1. ✅ 2026-02-05 15:30:00 UTC
   🔧 Service: Authorization
   📝 Action: Create Role Assignment
   📦 Resource: Contributor

2. ✅ 2026-02-05 15:32:15 UTC
   🔧 Service: Resources
   📝 Action: Create Resource Group
   📦 Resource: new-project-rg
   
... and 13 more result(s)

💡 To see raw JSON data, ask: 'show me the raw data'
```

### For Other Queries (non-Azure Activity):
Falls back to clean table format with truncated values.

---

## Key Improvements

✅ **PIM Scan Output:**
- Clear who/who/when format
- No JSON clutter
- Only shows activations (not activities until requested)

✅ **Azure Activity Output:**
- Service-focused presentation
- What changed, how, and when
- Visual status indicators
- No raw resource IDs or JSON

✅ **Smart Formatting:**
- Automatically detects Azure Activity results
- Formats appropriately based on content
- Limits output to 20 items (with count of remaining)
- Provides hint to view raw data if needed

✅ **User Experience:**
- Easy to scan visually
- Action-oriented information
- No technical clutter
- Clear next steps

---

## Example Interactive Session

```
> scan

✅ Found 1 PIM elevation(s)

1. 👤 Who: john.doe@contoso.com
   🔐 Authorized by: Self (self-service activation)
   ⏰ Time window: 2026-02-05 08:30:00 → 2026-02-05 16:30:00 UTC (8.0h)
   📝 Reason: Emergency deployment

💡 To see what changes a user made during elevation:
   > What did john.doe@contoso.com do?

> What did john.doe@contoso.com do?

📋 Azure Changes by john.doe@contoso.com:

Found 3 change(s):

1. ✅ 2026-02-05 08:35:22 UTC
   🔧 Service: Compute
   📝 Action: Create or Update Virtual Machine
   📦 Resource: prod-vm-01
   📂 Resource Group: production-rg

[... etc ...]

> What storage changes were made?

Found 2 result(s):

1. ✅ 2026-02-05 10:05:33 UTC
   🔧 Service: Storage
   📝 Action: Delete Storage Account
   📦 Resource: tempstorageacct

2. ✅ 2026-02-05 12:20:15 UTC
   🔧 Service: Storage
   📝 Action: Create Storage Container
   📦 Resource: backups

> exit

👋 Goodbye!
```
