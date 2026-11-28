# 0002 Roles run as cloud scheduled tasks on the subscription

Status: accepted, 28 Nov 2026

Each AI role is a cloud scheduled task in the owner's Claude account: a saved prompt, a model and a start address. A dispatcher script in the pipeline calls the start address with a ticket's ID, and a new cloud session does that one role's work. The sessions draw on the Claude subscription. No API account is opened, and usage credits stay off.

Rejected: an API account. Also a coordinating agent (Claude Projects) to run the line; that is kept for unplanned work.

Consequences: the work is limited by the subscription's allowance and by 30 starts an hour for each task. The saved prompts live in the Claude account, outside the repository, so no pull request can change them. Each prompt names its branch, because a cloud session otherwise names it `claude/...`.
