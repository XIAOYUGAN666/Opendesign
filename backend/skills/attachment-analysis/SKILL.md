---
name: attachment-analysis
description: Use when reading user-uploaded attachments through /attachments/ virtual paths.
---

# Attachment Analysis

## Instructions

- Use `/attachments/` paths instead of real storage paths.
- Summarize attachment identity before analysis: display name, type, and available extracted text.
- Do not expose backend storage roots.
- Mention when an attachment lacks extracted text or requires manual review.
- Use quotes sparingly; prefer concise summaries with attachment path references.
