---
name: suggest-edits
description: Suggest edits to a Crew (RudderCrew) message that is waiting for approval, and put them on its review card for the person to accept, change or ignore. Use when the review card's "Make edits" button sends "Suggest edits for the message … waiting for approval on the Crew card (decision …)", with or without "My suggestions: …" after it, when its "Ask Claude for suggestions" button sends "Suggest ideas to improve the message … (decision …). Don't rewrite it.", or when the person asks Claude to improve, tighten, rewrite or suggest changes to a held Crew email, Slack message, SMS or LinkedIn message before they approve it.
compatibility: The Crew MCP with analytics_getMessage and analytics_suggestEdits (check tools/list), and decisions:write (the person's role over the sign-in, or a token with the reviews scope). The review card shows the suggestion in chat apps that draw MCP App views, such as Claude and Claude Desktop.
---

# Suggest edits to a message waiting for approval

A Crew Agent can hold a message for a person to approve before it is sent. The person reviews it on
Crew's **review card** in the chat. This skill writes suggested edits for that message and puts them
**on the card**, where the person compares them with Crew's draft and decides: accept them, change
them, or ignore them. Claude never sends the message and never approves it.

## Steps

1. **Find the message.** The request names the decision id (`dec_…`). If the person asked in their
   own words, find the waiting message with `analytics_listWaiting`.
2. **Read its text, without drawing a second card.** If every part of the message (subject, body, or
   whatever parts the channel has) is not already in this conversation word for word, read it with
   `analytics_getMessage`. Do not use `analytics_get` for this: it draws another review card under
   the one the person is already using. In a review run, reading the message with `analytics_get`
   drew that second card every time.
3. **Check it still waits.** If `waiting` is false, say in one line that the message is no longer
   waiting for approval, and stop.
4. **Write the suggestion.**
   - Change only what makes the message better for the person receiving it. Keep the Agent's voice,
     the message's length and its purpose. Leave a part alone when it is already good.
   - **The person's own suggestions come first.** When the request ends with "My suggestions: …"
     (typed on the card), or they gave direction in their own words ("add a calendly link",
     "shorter", "less salesy"), make every one of those changes, then add your own improvements on
     top. Don't drop or water down one of theirs; if one can't be done within a part's limit, say so
     in its note.
   - Don't add a link, a price or a claim they didn't give you and the message didn't already have.
     When a suggestion needs a detail you don't have (they ask for "a Calendly link" but give no
     address), put a short placeholder in square brackets, such as `[your Calendly link]`, and say in
     the note that they need to fill it in.
   - Each changed part keeps its key and fits its `limit`: within `maxChars`, on one line when
     `oneLine` is true, and never blank when `required` is true.
5. **Put it on the card** with `analytics_suggestEdits`:
   - `content`: only the parts you changed, each with its whole new text.
   - `notes`: one short line per change saying what changed and why ("Subject: names Snowflake so it
     reads as a reply to what she did"). Start the note of a change the person asked for with
     "Your suggestion:" ("Your suggestion: Body: adds your Calendly link before the sign-off"), so the
     card shows which changes were theirs and which were yours.
   - `askedWith`: when the request lists ideas the person ticked, or a suggestion they typed ("My
     suggestions: …"), pass them back here: `tickedIdeas` for each ticked idea and `ownSuggestion`
     for what they typed, each word for word as the request gave it and never text of your own. Leave
     it out when the request has neither. The card shows them as "Sent as your feedback:" and sends
     them with the person's edit, so Crew can write reviewer rules from them when the review comes
     from a person who can edit Agents or from a Decision reviews token.
   If nothing is worth changing, say so in one line and don't call it.
6. **Reply in a line or two.** Say what you changed in general terms ("tightened the body and made
   the subject specific"), and that you made the changes they suggested. **Do not write the new text in the chat**: the card shows it, and the
   person decides there. Don't offer to send it, and don't call `analytics_approve` or
   `analytics_editAndSend`.

## When the person asks for ideas, not edits

The card's **Ask Claude for suggestions** button sends "Suggest ideas to improve the message …
(decision …). Don't rewrite it." Then:

1. Find and read the message as in steps 1–3 above.
2. Think of 3 to 5 changes worth making, the most useful first. Each idea is one short line that
   says what to change and why ("End with one clear ask, such as a 15-minute call, instead of an
   open offer"), never the new text itself. Same rules as edits: keep the Agent's voice and purpose,
   and don't propose a link, price or claim the message doesn't already support.
3. Put them on the card with `analytics_suggestEdits`, passing `ideas` and **no** `content` or
   `notes`.
4. Reply in one line: the ideas are on the card, and the person ticks the ones they want and clicks
   **Make edits**. Don't list the ideas in the chat.

The picked ideas come back as the person's own suggestions ("My suggestions: …") when they click
**Make edits**; apply them as in step 4 above, each with a note starting "Your suggestion:", and
pass them back in `askedWith` as in step 5.

## When the request is about your suggested version

Once your edits are on the card, the person can ask for more on top of them instead of starting
again from Crew's draft. The request then says "your suggested version", meaning the `content` you
passed in your last `analytics_suggestEdits` call for this message in this conversation (every part
you left out is Crew's):

- **Ideas on it:** "Suggest ideas to improve your suggested version of the message … Don't rewrite
  it." Write ideas for that version, as above, and call `analytics_suggestEdits` with `ideas`
  **and**, as `content`, that version unchanged, so the card knows which version the ideas are for.
  No `notes`.
- **Edits on it:** "Suggest edits for the message … building on your suggested version. My
  suggestions: …". Start from that version, not Crew's draft, and make the person's changes on top
  of it. Pass `content` with the whole new text of every part that differs from Crew's draft, the
  earlier changes included, and notes for the changes you make now.

If you made no suggestion for this message earlier in this conversation, work from Crew's draft as
usual.

## When the call is refused

- `CONFLICT` (`ALREADY_DECIDED`): the message was approved, sent, rejected or replaced meanwhile.
  Say so in one line.
- `BAD_REQUEST`: a part broke a rule (an unknown key, a blank required part, no change at all, or
  neither `content` nor `ideas`). Fix that and call once more.

The tools, their scopes and refusals are in
[`workspace-setup/references/mcp-map.md`](../workspace-setup/references/mcp-map.md) → Decisions.
