---
agent:
  instructions: Use this search API to find relevant content across this site with keywords or natural-language queries, instead of crawling individual pages. Results are returned in Markdown.
  endpoint: https://platform.kimi.ai/docs/.well-known/search?q={query}
  method: GET
  documentation: https://developers.cloudflare.com/ai-search/how-to/search-for-agents/
---

> ## Documentation Index
> Fetch the complete documentation index at: https://platform.kimi.ai/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# Platform Changelog

> Review historical Kimi Open Platform feature releases, model launches, product improvements, and issue fixes.

This page is updated periodically with Kimi Open Platform product updates and related documentation changes.

**November 2026**

### 🔒 Privacy Policy update

Updated the [Privacy Policy](https://platform.kimi.ai/docs/agreement/userprivacy.md) with revised disclosures on how we collect, use, and share personal information, and the rights and choices available to users.

### 🤖 GitHub repository resources for Hosted Agents

When creating a session or trigger, you can now mount public or private GitHub repositories and specify a branch, full commit SHA, and mount path. Agents can read code, modify files, and run tests directly, making this suitable for code review, bug fixes, and code migration tasks.

* **Repository bindings**: `SessionResource` adds the `github_repository` type, with up to 4 repositories per session by default. Repository bindings cannot be added, modified, or deleted after session creation, and responses include `created_at` and `updated_at`.
* **Configuration validation**: Creating or updating a session or trigger synchronously rejects invalid URLs, `checkout` values, or mount paths, path conflicts, duplicate repository URLs, and self-hosted environments (which do not support automatic mounting). Duplicate URLs and path conflicts return field-level errors.
* **Repo skills**: Once a repository is prepared for the first time, the platform discovers `SKILL.md` files inside it. A normal resume does not rescan; repo skills with the same name—whether across repositories or alongside an attached skill—coexist and are distinguished by their paths.
* **Workspace recovery**: A normal checkpoint resume preserves uncommitted changes and local commits without re-cloning; a fresh sandbox rebuilds from the first successfully checked-out commit. Changes not saved to a persistent checkpoint cannot be recovered.
* **Preparation errors**: `SessionErrorType` adds 5 error categories for repository authentication, checkout, permission, repository not found, and clone failures to report asynchronous repository preparation errors.

See the [GitHub Repositories guide](https://platform.kimi.ai/docs/hosted-agents/github.md).

### 🔔 Project Webhooks for Hosted Agents

After changes to resources in your project are committed, Project Webhooks can send signed event notifications to your configured HTTPS endpoint so you can update business state, process follow-up work, or respond to failures.

* **Event subscriptions**: Covers 35 event types across 7 resource groups—sessions and child threads, vaults and credentials, agents, triggers, trigger runs, execution environments, and memory stores. Each project can store up to 32 Webhooks, and new configurations are disabled by default.
* **Configuration management**: Supports creating, listing, getting, updating, enabling/disabling, and deleting configurations, as well as rotating signing secrets. The full `signing_secret` is returned only when creating or rotating a secret.
* **Security**: Follows the Standard Webhooks signature specification. Receivers should verify the signature and timestamp, deduplicate by event ID, and return a 2xx response once the event is reliably received.
* **Delivery rules**: Events may arrive more than once or out of order. Each event-target combination is attempted at most 3 times with a 10-second timeout per request. If final failed tasks within a 24-hour window exceed 20, the platform automatically disables the configuration.
* **State reconciliation**: Notifications do not include full resource snapshots or guarantee a complete change history; query the resource API after receiving a notification for details and the latest state.

See the [Project Webhooks guide](https://platform.kimi.ai/docs/hosted-agents/webhooks.md).

**October 2026**

### 📦 Batch API now supports Kimi K3.1 Pro and Kimi K3

The Batch API now supports the `kimi-k3.1-pro` and `kimi-k3` models (previously limited to `kimi-k2.7-code` and `kimi-k2.6`), available on both the CN and Global platforms. Batch inference is still priced at 60% of standard rates; batch jobs on `kimi-k3.1-pro` and `kimi-k3` are also charged Cache Write fees, and because batch requests are processed asynchronously and concurrently, cache hits are provided on a best-effort basis. See the [Batch API Guide](https://platform.kimi.ai/docs/guide/use-batch-api.md) and [BatchJob Pricing](https://platform.kimi.ai/docs/pricing/batch.md).

**September 2026**

### 🔍 Web Search API

Launch web searches through `/v1/tools/search` and `/v1/tools/search_pro` and get structured results — ideal for Agent applications that orchestrate their own search logic. Organization- and project-level QPS limits are supported. See [Web Search Basic](https://platform.kimi.ai/docs/api/tools-search.md), [Web Search Pro](https://platform.kimi.ai/docs/api/tools-search-pro.md), [Web Search Best Practices](https://platform.kimi.ai/docs/guide/best-practices-for-web-search.md), and [Web Search Pricing](https://platform.kimi.ai/docs/pricing/websearch.md).

### 💰 Billing method change

Account usage is now deducted at a uniform ratio of 50% cash and 50% vouchers. When either balance is depleted, all subsequent usage is deducted from the remaining balance type. Users with signed contracts follow their contract terms and continue to prioritize voucher usage — they are not affected.

**August 2026**

* The `kimi-k2.5` and all `moonshot-v1` series models (including `-vision-preview` and `moonshot-v1-auto`) were retired across all platforms. Calls to these models now return a 404 "model not found" error. Please migrate to [Kimi K3](https://platform.kimi.ai/docs/guide/kimi-k3-quickstart.md).
* Files API updates: newly generated file IDs now carry the `file_` prefix; improved parsing of complex content such as tables and formulas; images are no longer OCR'd for text extraction (for image understanding, upload images with `purpose=image`; see [Use Vision Models](https://platform.kimi.ai/docs/guide/use-kimi-vision-model.md)); files uploaded with the same name as an existing file are automatically renamed by the server.

**July 2026**

### 🚀 Kimi K3 available on the Open Platform API

Kimi K3 — our flagship model for long-horizon coding and end-to-end knowledge work — is now available through the Open Platform API, with a 1M token context and leading overall intelligence. See the [Kimi K3 Quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-quickstart.md). At the same time, `kimi-k2.5` and the `moonshot-v1` series are no longer offered to newly registered users; the Global edition added email verification-code sign-up/login and email & Google account binding management. The account overview now shows current-day spending, and the platform Terms of Service have been updated.

**June 2026**

* Added organization-level API IP allowlists for finer enterprise security control.
* Released Kimi K2.7 Code through the Open Platform API, followed by a HighSpeed variant; custom top-up amounts are now supported.

**May 2026**

* The `kimi-k2` series (including `kimi-k2-0905-preview`, `kimi-k2-0711-preview`, `kimi-k2-turbo-preview`, `kimi-k2-thinking`, and `kimi-k2-thinking-turbo`) was retired and is no longer maintained or supported. Please migrate to [Kimi K3](https://platform.kimi.ai/docs/guide/kimi-k3-quickstart.md).
* Added automatic balance top-up and top-up amount configuration.

**April 2026**

* The Batch API is now open to all users for lower-cost large-scale asynchronous inference — see [Use the Batch API](https://platform.kimi.ai/docs/guide/use-batch-api.md).
* Released Kimi K2.6 through the Open Platform API.

**January 2026**

* Released Kimi K2.5 through the Open Platform API; discontinued `kimi-latest`.

**December 2025**

* Added organization verification, member invitations, and multi-account organization support to the Global Open Platform.

**November 2025**

* Released Kimi K2 Thinking and its Turbo variant, increased default TPM limits across tiers, and reduced Kimi Turbo prices; discontinued `kimi-thinking-preview`.

**October 2025**

* Updated Kimi CLI and K2 quickstart documentation, ended the Kimi Turbo half-price promotion, refreshed K2VV and sales information, and retired manual Context Cache list views.

**September 2025**

* Launched the `kimi-k2-0905-preview` model.

**August 2025**

* Released the Kimi K2 high-speed model `kimi-k2-turbo-preview` and launched the Global Open Platform developer forum.

**July 2025**

* Released the Kimi K2 model `kimi-k2-0711-preview`; launched Kimi Playground with streaming output and third-party and ModelScope MCP server configuration; added API access to Formula Tools and improved Global top-up and voucher terms.

**May 2025**

* Released the Kimi Thinking model `kimi-thinking-preview`; launched the Global edition of Kimi Open Platform.

**April 2025**

* Reduced model product pricing; added support for inviting and managing organization members; fixed an issue where the cursor could not move in the name field when creating a project.

**February 2025**

* Launched the `kimi-latest` model; added support for exporting organization monthly bills; fixed project rate limit display issues; added support for project daily and monthly spending alerts.

**January 2025**

* Launched the `moonshot-v1-vision-preview` model; added support for organization project management; added support for overseas phone number registration and login.

**December 2024**

* Optimized the resource management list copy interaction to use hover and click; optimized resource list sorting by upload time, from newest to oldest; added support for multiple accounts under one verified business entity; fixed an invoice cancellation failure issue.

**November 2024**

* Context Caching is now available to all users, and cache renewal no longer charges the creation fee; added terms and agreements content to the documentation center; fixed frontend flickering after successful payment, invoice cancellation failures, and issues with editing and deleting API Keys.

**September 2024**

* Added frontend support for file resource management; split phone number rebinding into two frontend verification steps; added verification-code purpose descriptions to SMS messages; fixed an issue where the invoiceable amount was displayed incorrectly and an invoice issuance failure caused by spaces in the tax identification number; added bank transfer processing time display for business verification; added documentation for automatic disconnection and reconnection handling; launched web search.

**August 2024**

* Launched `moonshot-v1-auto`; added support for custom account balance alerts; added support for phone number rebinding; added support for account password login; reduced Cache storage costs; published the MoonPalace user guide; released the Kimi Enterprise API; added tier level display to basic user information.

**July 2024**

* Launched the Context Caching public beta and gradually expanded it, adding practice blogs and the developer community; released MoonPalace, the Kimi API debugging tool, along with user spending analysis and organization verification capabilities.

**June 2024**

* Optimized the API Key count limit; published the first Context Caching practice blog for Kimi API Assistant; published the "Affordable Long-Text Processing" blog; added support for voucher validity periods.

**May 2024**

* Launched the Blog space; added Dark Mode support for Open Platform; launched invoice management.

**April 2024**

* Launched Tool Calling; launched identity verification; added support for the balance monitoring API.
