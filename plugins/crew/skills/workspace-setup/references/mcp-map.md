# MCP capability map

What the relevant MCPs can do, what they can't, and how to reason when something is missing.

Treat the specifics below as **observed at a point in time, not guaranteed**. Permissions differ per token, per workspace, and per user. Capabilities get added. Always let an actual tool response override this document — and when it does, that's worth telling the user, because it usually means either a scope change or a product change.

## Contents

- [Signing in and permissions](#signing-in-and-permissions)
- [Crew MCP](#crew-mcp)
- [Workspace features](#workspace-features)
- [RudderStack MCP](#rudderstack-mcp)
- [Optional context sources](#optional-context-sources)
- [Reasoning about gaps](#reasoning-about-gaps)
- [The paste-ready artifact pattern](#the-paste-ready-artifact-pattern)

## Signing in and permissions

**The sign-in picks the workspace.** The plugin's Crew server signs in with OAuth (in Claude Code: `/mcp`, the Crew server, Authenticate). Someone who belongs to several workspaces chooses one while signing in, and every tool then works in that one; no tool takes a workspace parameter. Confirm which workspace is connected before writing anything (`context_get` returns its name): writing a customer's agent into the wrong workspace is an expensive mistake. To switch, clear the Crew server's authentication in `/mcp` and sign in again.

**Over the sign-in, Claude has the user's role, nothing more.** Crew reads the role itself rather than from the token, so a role change applies within minutes, without signing in again. The two roles:

| Role     | Holds                                                                                                                                                               | Cannot                                                                                                                                                                                    |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `member` | Reads Agents, decisions, the event catalog, channels, MCP connections and webhooks, and acts on decisions (approve, reject, edit and send)                          | Everything else: seeing people or accounts; creating or changing Agents, dry runs, channels, webhooks, the event catalog or connections; the Context page, workspace settings and members |
| `admin`  | Everything a member can, plus seeing people and accounts, creating and changing Agents, channels, webhooks, events and connections, workspace settings, and members | —                                                                                                                                                                                         |

An admin changes a person's role under Settings → Members. The roles are configured outside the app and can grow, so a tool's own `FORBIDDEN: Missing permission: <slug>` is the authority on what the current role lacks.

**A personal access token carries a scope instead of a role.** Tokens (Settings → MCP → Access tokens) are for scripts and clients without OAuth. Each is minted in one workspace and stays there:

| Scope     | Adds                                                                                                                                   |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `read`    | Agent, decision, catalog and channel reads                                                                                             |
| `write`   | Agent writes, dry runs and Calibrate                                                                                                   |
| `people`  | Everything `write` has, plus people and enrichment results (`users_*`, `enrichment_preview`, ...), API connections and `webhooks_list` |
| `setup`   | Everything `people` has, plus `webhooks_create`, the account event rule writes (`accounts_saveEventRule`, `accounts_deleteEventRule`) and the choice of HubSpot companies |
| `reviews` | Reads, the decision actions (approve, edit and send, reject), and people reads; no Agent or webhook writes                             |

## Crew MCP

**The session's own tool list wins.** This map names every Crew tool by its full name, grouped by what it works on, with what each tool's description leaves out. Where a tool this session lists differs from it (renamed or new), the list is right and the map is behind: say so to the user, because it means a product change. A tool's own description and refusals outrank the notes here too. A tool this map names but the list lacks may only be unlisted: look for it with `crew_searchTools` first. Only when search does not find it does the role or token lack its permission, or is the map behind.

### Tools not in your list

`crew_searchTools`, `crew_runReadTool`, `crew_runWriteTool`, `crew_runDestructiveTool`

- Every sign-in may be listed only the most used tools; the rest of Crew's own tools are found, not listed.
- `crew_searchTools` finds a tool that is not in your list. Give `query` a few words on what you want to do and it returns up to 5 matches, each with its description, its inputs and the run tool that runs it. Or give `areas` up to 3 area ids and it lists every unlisted tool of those areas, one line each and without inputs; search a tool's exact name to get them. It finds only Crew's own tools. The outside tools an Agent calls during a decision are `mcp_listTools`.
- A run tool takes the exact tool `name` the search gave and its `arguments`, and answers exactly as that tool would, refusals included. A tool runs only through the run tool of its own kind; a tool of another kind is refused, and the answer names the right run tool. A tool already in your list is refused too: call it directly. `crew_runReadTool` runs a tool that only reads. `crew_runWriteTool` runs a tool that creates or changes something. `crew_runDestructiveTool` runs a tool that deletes, overwrites, sends or publishes something.
- A run tool changes nothing about when to ask first: ask as this map and the found tool's own description say. For `crew_runDestructiveTool`, get the person's yes to exactly that action before the call, every time.
- A sign-in is offered a run tool only when its permissions open at least one tool of that kind. An admin has all four tools. A sign-in that can only read, such as a `read` token, has `crew_searchTools` and `crew_runReadTool`.

### Agents

`agent_bodySchema`, `agent_list`, `agent_get`, `agent_create`, `agent_update`, `agent_rename`, `agent_delete`, `agent_listVersions`, `agent_getVersion`, `agent_checkRestore`

- `agent_bodySchema` first, every authoring session.
- `agent_create` stores the body as the published version 1; action ids another Agent already uses are re-minted on both halves. The state a new Agent starts in, and what `agent_update` can move it to: `agent-schema.md` → "Runtime state, drafts and publishing". `agent_update` carries no body.
- `agent_listVersions` and `agent_getVersion` read published releases; `agent_checkRestore` says what would stop one going back on, and `draft_replaceFromVersion` loads it into the working copy.
- `agent_delete` removes the Agent and its history for good: ask first.

### Drafts

`draft_createForSkill`, `draft_createNew`, `draft_createFromSkill`, `draft_get`, `draft_getForSkill`, `draft_list`, `draft_save`, `draft_discard`, `draft_replaceFromVersion`, `draft_publish`, `draft_convertToStrategy`

- The working copy of a published Agent. Saves are revision-checked.
- `draft_publish` publishes a working copy and never changes the Agent's runtime state. Onto a Live Agent it reaches real customers: `agent-schema.md` → "Runtime state, drafts and publishing" has the rule.
- `draft_convertToStrategy` rewrites an Options Agent as a Decide-strategy working copy, with no model involved, and publishes nothing; it is refused where the workspace has no Decide strategies.

### Dry runs and replays

`preview_tryEvent`, `preview_start`, `preview_get`, `preview_listRecent`, `preview_addCase`, `preview_removeCase`, `preview_editEvent`, `preview_resetEdits`, `preview_rerun`

- `preview_tryEvent` is a synchronous dry run on one event, or on a list of up to 10 with one answer each. For several people or events, always one call with a list. It needs no webhook and no past decisions, and can time out on research-heavy Agents. With `followUpOf: <a delivered decision id>` in place of `event` it rehearses the Agent's next follow-up after that message (Live or Shadow), standing the follow-up gap later with the person's history as of then: the way to read follow-up guidance before going Live.
- `preview_start` replays a draft against decisions the Agent already made, and `preview_get` reads the run; `preview_listRecent` lists recent runs.
- Choose by what is being tested. A replay scenario is a past decision of the Agent, replayed as of the time it was made, on the published Agent and on the draft, and the run is kept. For an event that never happened, a person the Agent has not decided on, or an Agent that has never fired, use `preview_tryEvent`: it runs one version on an event you write, as of now, and keeps nothing.
- A replay's scenarios can be changed. `preview_addCase` adds a past decision of this Agent as a scenario: find its id with `analytics_list`, and name the outcome there to find decisions that ended in no action. `preview_removeCase` removes one. `preview_editEvent` changes a scenario's event name, or sets and unsets its properties by dot path (`address.city`); properties it does not name keep their values, and the person, their profile and their earlier events cannot be changed. `preview_resetEdits` puts one scenario, or every edited one, back to the event as it was recorded.
- Adding, editing and resetting run nothing. Call `preview_rerun` with the keys of the scenarios that changed, then read the run with `preview_get`. When a scenario's event was edited, say so with the answer and name the change: it describes an event that did not happen.
- A replay tests the draft it was started with. After the draft changes, `preview_get` reports `draftStale`; call `preview_start` again with `fromRunId` set to that run, and the new run uses the same scenarios and edits. When it answers `reused: true`, a run for the new draft already existed and the scenarios it lacked were added to it: run only the keys in `carriedCaseKeys`.
- Read the whole `preview_start` answer when `fromRunId` was set. `leftOut` lists scenarios that were not copied because the published Agent no longer listens for their event: name them to the person. `sampled: true` means none of the requested scenarios ran and the run holds the server's own sample: say so before reporting its results.
- `preview_rerun` answers NOT_FOUND when any `caseKey` is not in the run, and runs nothing. Read the run again with `preview_get` for the current keys.
- A dry run and a replay both cost money. A replay runs each scenario twice, once on the published version and once on the draft; before running more than five scenarios in one call, tell the user the count and wait for their yes. They run the Agent's read-only tools for real (a tool that does not declare itself read-only is refused, unless a person marked it read-only in the app: `agent-schema.md` → "Tools in Shadow and dry runs") and can fetch and cache enrichment results; only the send is suppressed, and no decision is stored.

### Decisions

`analytics_list`, `analytics_listWaiting`, `analytics_get`, `analytics_getMessage`, `analytics_getAnalytics`, `analytics_getExecution`, `analytics_getLineage`, `analytics_getSkillVersionMetrics`, `analytics_getReviewerRules`, and the decision actions `analytics_approve`, `analytics_editAndSend`, `analytics_reject`, `analytics_suggestEdits`, `analytics_submitVerdict`, `analytics_saveFeedback`

- Reading: `analytics_list` and `analytics_get` are the decisions with their signals, rationale, judge verdict and generated content; `analytics_getAnalytics` the aggregates; `analytics_getExecution` every tool call behind one decision, with `ok` and `errorText`; `analytics_getLineage` the sequence a decision belongs to; `analytics_getSkillVersionMetrics` the outcomes per published version. Pass every outcome to count everything; `pageSize` is 25, 50 or 100. `analytics_listWaiting` is every message waiting for approval, oldest wait first, 25 a page by `cursor`: use it to review waiting messages, since acting on one never shifts its pages. Its rows hold no message text; open one with `analytics_get`. `analytics_getExecution` is the only place a tool refused in Shadow shows up.
- Suggesting edits: `analytics_getMessage` reads one message's parts (key, text, limit) and whether it still waits, and draws no review card, unlike `analytics_get`. `analytics_suggestEdits` shows suggested parts and a note per change, or with `ideas` a short list of changes to make, on the message's review card; it sends and saves nothing and needs `decisions:write`. The [`suggest-edits`](../../suggest-edits/SKILL.md) skill is the procedure.
- Reviewer rules: `analytics_getReviewerRules` reads the rules one decision used and the rules Crew wrote from its review, and whether Crew has finished writing them. The review card polls it after an edit or a rejection. A review writes rules only when it comes from a person who can edit Agents or from a token with the `reviews` scope, and never for an account decision; a `reviews` token cannot remove a rule, which needs the Agent page. `analytics_editAndSend` and `analytics_reject` take an optional `feedback`, and `analytics_suggestEdits` an optional `askedWith`: pass them only with what the person ticked or typed, word for word from the card's request, never text of your own, and leave them out for an edit or a rejection the person wrote by hand. The card shows the text it sends as "Sent as your feedback:".
- The decision actions need `decisions:write`: the role over the sign-in, or a token with the `reviews` scope. `analytics_approve` and `analytics_editAndSend` send a waiting message to a real person, on a Live Agent only: ask first, every time. `analytics_reject` sends nothing. `analytics_submitVerdict` reviews a decision as the Decisions page does, and a review is final; `analytics_saveFeedback` changes only its note.

### Workspace context and events

`context_get`, `catalog_list`, `catalog_get`, `webhooks_create`, `webhooks_list`

- `context_get` is the workspace memory (workspace.md) and the workspace's name. Read-only here: editing it is the Context page in the app, and saving needs the `admin` role.
- `catalog_list` and `catalog_get` are the events the workspace actually receives, per webhook, with their property paths. Read them before writing triggers. Importing a catalog file, editing descriptions and marking a property as an identifier are on the Events page only.
- `webhooks_create` needs `webhooks:write` and answers with the webhook's `url` and bearer `token`, once: they cannot be read again over MCP, so save them where the user can reach them (`events-catalog.md` → "Test events from Claude Code" has the file and the URL's shape). `format: "rudderstack"` (the default) takes RudderStack calls as they are. `webhooks_list` never returns a token. A webhook carries a `rudderstack` block only when Crew's own RudderStack link is on ([Workspace features](../../../README.md#workspace-features)). Editing, revoking and revealing credentials stay in the app.

### Channels

`channels_list`, `channels_get`, `channels_resources`, `channels_updateLimits`, `channels_setSenderDomain`

- `channels_list` gives each channel's id, type and recipient identifier: a Live action needs a real channel id. `channels_get` adds one channel's non-secret settings, its sender limits (`config.limits`) and, for a paced channel, its Live usage (`pacing`).
- `channels_list` and `channels_get` name, in `events`, what a channel reports back about its sends (a reply, a bounce, an accepted LinkedIn connection). Each is an event name for a trigger or a success event. It arrives for every Agent's sends on that channel, so an Agent that acts only on its own adds the condition `resolved_agent_id` = `@self` to that trigger or success event (`agent_bodySchema` has the rule).
- `channels_resources` lists what an action on a channel can pick: Slack conversations, Customer.io emails, WhatsApp templates, CleverTap, Braze and HeyReach campaigns, on a LinkedIn account connected through Crew (`auth_method` `managed`) its LinkedIn actions, and on the Salesforce channel the Writable fields an "Update Salesforce account" action may write (append an item to the action's `salesforceFields`, then set its value). Copy an item's `bind.fields` unchanged onto the action (`bind.on` `action`) or its action policy (`policy`). An item that needs attention has no `bind`; its `detail` says what the user fixes in the app.
- `channels_updateLimits` sets one sender's limits and `channels_setSenderDomain` one domain's daily cap. Both need `channels:write`, which only a role over the sign-in holds (no token scope grants it). Ask first: raising a limit can release messages waiting on that sender.
- Connecting a channel holds a credential, so it is done in the app.

### Tools an Agent can call

`mcp_list`, `mcp_listTools`, `apiconnections_list`, `apiconnections_get`, `apiconnections_updateInputs`

- `mcp_listTools` gives every tool an Agent can bind, with its exact name for `agentToolNames`. Each tool's `enrichmentReadAllowed` is the dry-run gate's answer: `true` means it runs in a dry run and in Shadow; `false` means it may be refused there (`agent-schema.md` → "Tools in Shadow and dry runs"). `mcp_list` shows the outbound MCP connections and whether each grant still works.
- `apiconnections_list` and `apiconnections_get` need `skills:write` or `apiconnections:write`. `apiconnections_updateInputs` replaces a connection's declared inputs, needs `apiconnections:write`, and drops every cached result of every enrichment on that connection: ask first.

### People, enrichments and accounts

`users_list`, `users_get`, `enrichment_list`, `enrichment_get`, `enrichment_create`, `enrichment_update`, `enrichment_disable`, `enrichment_dependents`, `enrichment_preview`, `enrichment_refresh`, `enrichment_invalidate`, `enrichment_personResults`, `enrichment_getGeneration`, `enrichment_health`, `enrichment_suggestOutputs`, `accounts_list`, `accounts_get`, `accounts_listEventRules`, `accounts_saveEventRule`, `accounts_deleteEventRule`

- **A person's facts need `users:read`**: `users_list`, `users_get`, `enrichment_preview`, `enrichment_refresh`, `enrichment_personResults`, `enrichment_getGeneration`, `accounts_list` and `accounts_get`. It comes from the role over the sign-in, or from a token with the `people`, `setup` or `reviews` scope; a default `read` or `write` token answers `FORBIDDEN: Missing permission: users:read`. Reading and writing enrichment definitions needs only an Agent or people permission (`skills:*` or `users:*`).
- `users_list` gives a person's `id`, which the enrichment tools take as `userPk`. `enrichment_preview` with `userPk` reuses that person's cached research (with `subject` it starts cold). A failed `enrichment_refresh` replaces the earlier result, good values included; `enrichment_invalidate` only marks it stale.
- `enrichment_update` and `enrichment_disable` reach every Live Agent that names the enrichment at its next event, with no publish step: ask first, and read `enrichment_dependents` to say which Agents. `enrichment_health` shows how each enrichment's lookups went; `enrichment_suggestOutputs` is a model call that proposes outputs from a brief.
- `accounts_list` and `accounts_get` are the companies the workspace's people are grouped into, where Accounts is on: ids, domains, people and the Agents that decided there. Read-only; every account write (merge, move, confirm, exclude a domain) stays in the app. An account id scopes `analytics_getAnalytics` (`accounts`) and is the sample `enrichment_preview` takes (`accountId`) for an enrichment whose `subject` is `account`.
- **An enrichment is about a person or an account.** With `subject: "account"` it runs once per account, not once per person, and what it finds becomes facts about that account: two people at one company share one run. It can research, or call an API connection or an MCP tool; research starts from the account's domain and name, and an account with no domain answers `missing_input`. It needs Accounts on. An account Agent reads the facts; a person Agent reads them only with `accountContext.enabled` in its body, and a message may use only the ones it lists as `mentionable`.
- `accounts_listEventRules`, `accounts_saveEventRule` and `accounts_deleteEventRule` are the workspace's account event rules: which event names are about an account and where its id is. An account Agent (`subject: "account"`) receives only events whose name has one, and the three events of [HubSpot companies](#hubspot-companies), which need none. The read needs any one of `users:read`, `skills:read` or `catalog:read`, so every role and token scope has it, and it answers whether or not account decisions is on. The two writes need `webhooks:write`: a role that can create webhooks, or a token with the `setup` scope. Saving a rule with `about: "account"` stops events of that name creating people and reaching person Agents, and deleting one reverses that: ask first, and say so. `account-agents.md` → "The account event rule" has the fields and refusals.
- Profile enrichment, Accounts and Account decisions are workspace features: [Workspace features](../../../README.md#workspace-features).

### HubSpot companies

`hubspotconnection_get`, `hubspotconnection_properties`, `hubspotconnection_owners`, `hubspotconnection_saveWriting`, `accountsources_get`, `accountsources_preview`, `accountsources_save`, `accountsources_setStatus`, `accountsources_agentRun`, `accountsources_startAgentRun`

- Crew reads the companies of the user's HubSpot into accounts and checks for changes about every minute. It is a [workspace feature](../../../README.md#workspace-features), and needs Accounts on. When its tools are not in your list, `crew_searchTools` finds them.
- **The service key stays with a person.** `hubspotconnection_get` says whether HubSpot is connected. When it is not, tell the user to paste a HubSpot service key under Settings → Integrations, and never take one in the chat.
- The order: `accountsources_preview` with the conditions (which companies), `accountsources_save`, the Agent in Shadow, then `accountsources_setStatus`. Every property that has a value becomes a fact named `hubspot_<property>`; there is nothing to pick. `hubspotconnection_properties` finds a property's name and its options: give it `q`.
- **`accountsources_setStatus` with `on` starts the reading: ask first.** Each new company goes to every account Agent that triggers on `Account Found` and is in Shadow or Live, and each decision uses AI models. Say how many companies match and which Agents will decide. `accountsources_save` on a source that is on can bring in more companies: ask first there too.
- An Agent turned on after the companies were read never got their events. `accountsources_startAgentRun` runs it once on each of them, and a Live Agent acts on every one: ask first, with the count from `accountsources_agentRun`.
- What an account Agent triggers on: `account-agents.md` → "Companies from HubSpot".
- **`hubspotconnection_saveWriting` (through `crew_runDestructiveTool`) lets Agents change the user's HubSpot: ask first, with the exact properties.** `enabled: true` adds the HubSpot channel to the workspace, and `false` deletes it. `properties` replaces the list of company properties an Agent may write, so send the whole list. What you leave out stays as it is. A task needs the channel only, and no property on the list.
  - It is a [workspace feature](../../../README.md#workspace-features) of its own, and needs a sign-in whose role holds `workspace:manage`; no access token can call it. Without that, ask a person who has that role to do both on the Channels page in the app. Making a new property is always done there.
  - `writing.missingScopes` in the answer names what the user must add to the service key in HubSpot.
  - While the channel is deleted its Agents write nothing, and an action that waits for approval keeps waiting. Both work again once the channel is added back.
- An account Agent writes through that channel: `writing.channelId` in `hubspotconnection_get` is its id, and `agent_bodySchema` has the action. `hubspotconnection_owners` (through `crew_runReadTool`) lists who can own a company or get a task, with the id the action takes. When two people share a name, ask the user which one.

### Find companies and people

`crewdata_findCompanies`, `crewdata_findPeople`

- Search data Crew pays for, for companies and people to reach, where the workspace has Crew data search. Each answer states its `costUsd`: tell the user and keep a running total. A people search looks up email addresses only when called with `email`, which costs more for each person and takes longer: set it when the user asks for addresses, and read the tool's description for what comes back. Nothing is stored in Crew. To have an Agent work on someone found, add them to a [lead source](#lead-sources) where the workspace has Lead sources, or send an event about them to a webhook; `docs_ask` covers how. Both need `skills:write` or `users:write`.

### Lead sources

`leadsources_list`, `leadsources_get`, `leadsources_create`, `leadsources_update`, `leadsources_splitRule`, `leadsources_sample`, `leadsources_getSample`, `leadsources_importRows`, `leadsources_setSending`, `leadsources_listLeads`, `leadsources_listRuns`, `leadsources_listExclusions`, `leadsources_addExclusions`, `leadsources_removeExclusion`, `leadsources_listInclusions`, `leadsources_addInclusions`, `leadsources_removeInclusion`, `leadsources_runNow`, `leadsources_search`, `leadsources_actOnLeads`, `leadsources_listCompanies`, `leadsources_putBackCompanies`, `leadsources_approveRun`, `leadsources_closeRun`, and the lead gen templates `leadtemplates_list`, `leadtemplates_prepare`, `leadtemplates_draftMessages`, `leadtemplates_start`

- A lead source is a list of people that reaches Agents as `Lead Found` events, one for each person: people you import, people found by a search, or a watch that keeps looking. It is a [workspace feature](../../../README.md#workspace-features). Where it is on, it is the way to give an Agent people found in another tool or with `crewdata_findPeople`: no webhook is needed.
- **Tie the Agent to its source.** Its trigger is the event `Lead Found` with the condition `lead_source_id` = the source's `id`. The condition is required, one trigger for each source: without it the Agent cannot be published or turned on.
- **`leadsources_setSending` starts the sending: ask first, every time.** Each lead is sent once. One sent while its Agent is in Shadow does not go again when the Agent is Live, and a Live Agent can write to real people. Before you ask, say how many leads wait, which Agents take them, and whether each is in Shadow or Live. To review drafts first, import a few people as a source of their own.
- `leadsources_importRows` on a source with sending on sends: the people go to its Agents at once, once each, and a Live Agent can write to them. Read `sending` with `leadsources_get` first, and say how many you added and whether the Agent is in Shadow or Live. With sending off they wait.
- **Make a watch with `draft: true`.** Without it, `leadsources_create` starts the watch at once, and a started watch reads paid data then and on each run of its schedule. Try the draft with `leadsources_sample`, show the user what was kept and set aside, say what it reads and how often, and start it with `leadsources_update` (`status: 'active'`) after their yes.
- `leadsources_runNow`, `leadsources_search` and `leadsources_putBackCompanies` read paid data too: ask first. While sending is on, the people they find, and the ones `leadsources_actOnLeads` puts back, go to the source's Agents.
- Changing the rule of a source that has started checks the people it found again, and the ones the new rule keeps wait unless the call has `newlyKept: 'send'`. Pausing or archiving a source stops its runs and its sending; an Agent goes on with the people it already has.
- A template makes one source and one Shadow Agent from the company card: `leadtemplates_list`, `leadtemplates_prepare`, `leadsources_sample`, `leadtemplates_draftMessages`, `leadtemplates_start`, in that order. Have the user confirm the card before `leadtemplates_prepare`: it fills the template, and is not saved to workspace memory. `leadtemplates_start` starts a template's watch, which then reads paid data on its schedule: say what it reads and how often, and ask first. Leave sending off on a template's source: it turns on when that Agent goes Live, and the leads that wait go to it then. Say how many wait when you ask for that yes.
- `leadsources_addInclusions` keeps a source to the companies it lists, by website domain. The first domain sets aside every unsent lead at a company not on it, and each later add or `leadsources_removeInclusion` moves unsent leads in or out: say how many before you ask. A people watch knows a company only from the email it finds, so it still pays for that look-up for everyone its rule keeps. `inclusionNoDomain` on `leadsources_update` says what happens to someone whose company stays unknown. With sending on, people a list change brings back wait for review instead of going to the Agent.
- `leadsources_approveRun` lets a run that stopped at its spend limit go on. It needs an admin of the workspace, signed in: an access token is refused.
- `leadsources_listLeads` needs `users:read`. The other reads need `skills:read`, and the writes `skills:write`.

### Calibrate

`calibrate_eligibility`, `calibrate_start`, `calibrate_get`, `calibrate_getCard`, `calibrate_answer`, `calibrate_apply`, `calibrate_applyAnyway`, `calibrate_removeChange`, `calibrate_markKnownGap`, `calibrate_discard`, `calibrate_publish`, `calibrate_listRounds`, `calibrate_liveGate`

- The `calibrate` skill runs a Calibrate round by round; `calibrate_publish` publishes to Shadow, or to Live on the user's explicit yes. `calibrate_liveGate` says what would stop each action sending Live.

### Product docs

`docs_ask`, `docs_get`

- `docs_ask` answers one question from RudderCrew's public docs and names the pages it used. `isUncertain: true` means the docs did not clearly answer: read the `sources` with `docs_get` or tell the user, never guess. Each call runs a model on RudderCrew's side and takes a few seconds.
- `docs_get` lists every docs page, or returns one as Markdown. Use it for exact wording.
- Both describe the product, not this workspace. A skill here is the first source for a job it covers; use the docs tools for a question no skill answers.

### Not over MCP

By design: creating a workspace or inviting people, writing workspace context, importing a catalog file or marking an identifier, connecting a channel, linking a RudderStack workspace, changing a workspace feature or the setting that lets assistants take Agents Live, and anything else that handles a credential. There is no ingest tool either, but `webhooks_create` returns a URL and token Claude can post events to (`events-catalog.md` → "Test events from Claude Code"). For the rest, produce the artifact and hand it to the user.

**Shadow is the safe default for anything new.** A Shadow Agent decides on real events and records its drafts without sending, which is what you want while the drafts are being reviewed. Moving it Live is the user's decision: make the switch only on their explicit yes.

## Workspace features

Some capabilities are switched per workspace and are not self-serve: Profile enrichment, the built-in web tools, the HeyReach channel, Crew's own RudderStack link, learning and more. The plugin README's [Workspace features](../../../README.md#workspace-features) table lists each one, whether a new workspace has it, and how to tell from Claude whether it is on. When the user needs one that is off, name it and say who changes it, as that table does; don't look for a way around it. None is needed to get an Agent deciding in Shadow (`SKILL.md` → Stage 3 says when to raise them).

## RudderStack MCP

RudderStack's public MCP server (`https://mcp.rudderstack.com/mcp`, OAuth). It comes with RudderStack's `rudder-core` plugin (`/plugin marketplace add rudderlabs/rudder-agent-skills`, then `/plugin install rudder-core@rudder-agent-skills`), which signs in on first use; install it only that way, so there is one RudderStack server. It is the recon surface (`recon.md`) and the check that events leave RudderStack:

- **Reads:** sources (Reverse ETL sources too, with `list_sources` and `retl_type`), destinations and connections; each source's event names, schemas and properties; live events; per-destination event metrics and errors; Reverse ETL sync runs (`get_retl_source_syncs`) and the rows a run's destination refused (`get_retl_failed_records`).
- **Writes:** transformations: create or update one (`upsert_transformation`), test it on sample events before saving (`transformation_test_new`), and connect it to a destination.
- **Cannot:** create a source or a destination, connect one to the other, or start a Reverse ETL sync. Adding Crew's Webhook destination is the RudderStack app, Terraform or rudder-cli: the `connect-rudderstack` skill for event streams, the `connect-warehouse` skill for warehouse tables.

RudderStack also publishes agent skills for its own tools (the `rudderlabs/rudder-agent-skills` Claude Code marketplace: the MCP, Terraform, rudder-cli, tracking plans, Profiles). Use them for RudderStack mechanics; the skills here say what Crew needs.

OAuth expires. `invalid_grant` or a token-refresh failure means the connector needs reconnecting; that's a user action, not something to retry around. Ask, then retry once.

## Optional context sources

Never required, frequently valuable — they carry the customer's own framing rather than a reconstruction of it:

- **Call transcripts** (a meeting-notes MCP, for example). The strongest source for what the customer actually asked for, in their words and numbers. Prefer explicit listing over semantic search; proper nouns are often transcribed wrong.
- **Tickets** carrying use case, next steps, and named contacts. Status fields lag reality; treat them as weak signal.
- **Chat threads and wikis** — decisions and specs that never made it into a canonical doc.

When these are unavailable, proceed. A workspace built from recon plus the use case is perfectly serviceable; note which parts are unconfirmed.

## Reasoning about gaps

When an operation isn't available, diagnose before reacting. The three cases have different correct responses, and conflating them wastes time:

**1. Permission gate** — `FORBIDDEN`, `Missing permission: X`, `No approval received`.

The capability exists; this sign-in or token lacks it. Retrying is pointless. Do the operation in the UI instead, or with a role or token that has it. Then tell the user exactly which permission was missing, so their workspace admin or Crew contact can fix it once.

The common ones: `Missing permission: users:read` on a `users_*` tool or an enrichment tool that answers about a person, which on a token means it was minted without the `people` scope; and `Missing permission: webhooks:write` on `webhooks_create`, `accounts_saveEventRule` or `accounts_deleteEventRule`, which on a token means it lacks the `setup` scope. Over the sign-in, either means the role lacks the slug: an admin changes the role.

**2. Expired auth** — `invalid_grant`, token refresh failure.

Ask the user to reconnect the connector. Retry once after they confirm. Don't build workarounds around a dead token.

**3. Missing capability** — no tool exists for the operation.

Ask in order:

- Is there an **adjacent primitive**? (No event-ingest tool, but `webhooks_create` returns a URL to post to. No bulk operation, but there's a single-item one that can be repeated.)
- Can the **UI** do it? Then produce the artifact and hand it over.
- Is it **actually needed**? Sometimes the missing capability was only required by an approach that has a simpler alternative.

Say which case you're in when reporting to the user. "The MCP can't write context: only an admin saves the Context page in the app — here's the block to paste" is far more useful than "that didn't work."

## The paste-ready artifact pattern

The universal fallback. When Claude can't write directly, produce something the user can paste in one action.

Good paste-ready artifacts:

- **Complete.** No placeholders to fill, no "add your fields here."
- **Correctly formatted** for the destination — markdown for a context page, JSON for a catalog field.
- **Delivered with a location.** "Paste this into Context (`/context`), save, then turn automatic updates off."
- **Free of commentary inside the block.** Notes go outside it, so the block can be copied wholesale.

This is often the right answer even when direct write is available — a customer-facing workspace generally benefits from a human reviewing before anything lands.
