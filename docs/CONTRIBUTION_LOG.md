# Contribution Log and Evidence of Progressive Contributions

## 1. Purpose

This document records our team's contributions to the Pathly project. It describes how responsibilities are distributed between team members and provides traceable evidence of our work through YouTrack tasks, Git branches, commits, pull requests, and code reviews.

Our team consists of two members, Dinara Medeubek and Arthur Jaxygaliyev. We collaborate on system design, testing, integration, and project documentation while maintaining clearly defined individual responsibilities.

A contribution is considered completed when the corresponding work has been reviewed by the other team member and the pull request has been merged. Each contribution must be supported by verifiable evidence from GitHub and YouTrack.

## 2. Team Responsibilities

| Team Member | Main Responsibilities | Evidence of Contribution |
|---|---|---|
| Dinara Medeubek | Machine learning, AI functionality, business analysis, AI evaluation, and project documentation | Task-linked branches and commits, pull requests, reviewed documentation, AI implementation and evaluation records |
| Arthur Jaxygaliyev | Backend development, database design, API integration, frontend integration, and system implementation | Task-linked branches and commits, pull requests, reviewed code, API and database implementation records |

Both team members contribute to system design, testing, integration, and project documentation where applicable.

## 3. Contribution Tracking Log

Every pull request merged into `main` up to tag `pa2` (commit `3668e82`), taken from the Git history on 16 Dec 2026: merge commit, branch, the commits of the branch and their author, and the person who performed the merge. The YouTrack key is the one in the branch name and in the pull request title; the pull request title is the first line of the merge commit message.

**Reviewer.** Approvals are stored on GitHub, not in Git, and could not be read from the environment used to prepare this table. The reviewer of each pull request must be taken from its GitHub page ("Reviewers", "approved these changes") before this column is filled; it is not filled from memory.

**Known discrepancy.** Pull request #17 uses the key DIP-4 in its branch (`DIP-4-evidence-log`) and in its title (merge commit `8eede35`), but its single commit `8803f2c` has "DIP-3" in the message. Three of the four identifiers say DIP-4, so the task is recorded as DIP-4; the commit message is a typo. Git history is not rewritten to correct it.

### 3.1. Pull requests of Dinara Medeubek (17)

| Date merged | Team member (commit author) | YouTrack task | Contribution (pull request title) | Branch | Commits | Pull request | Merged by (merge commit) | Reviewer | Status |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-24 | Dinara Medeubek | DIP-6 | Add existing system comparison | `DIP-6-existing_system_comparison` | `f66f1f2` | [#10](https://github.com/Arthurmyn/Pathly/pull/10), merge `962f5d1` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-5 | Add literature review | `DIP-5-literature-review` | `2225ae5` | [#11](https://github.com/Arthurmyn/Pathly/pull/11), merge `61c3116` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-2 | Add interview records E3 and E4 | `DIP-2-interview-records` | `19f69d5` | [#12](https://github.com/Arthurmyn/Pathly/pull/12), merge `0f76c41` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-12 | Add verification and evaluation plan | `DIP-12-evaluation-plan` | `b6e1f2a` | [#13](https://github.com/Arthurmyn/Pathly/pull/13), merge `231279e` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-13 | Add project management and risks document | `DIP-13-project-management` | `63b635b` | [#14](https://github.com/Arthurmyn/Pathly/pull/14), merge `4ed9d60` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-17 | Add supervisor feedback log | `DIP-17-supervisor-feedback` | `0307657` | [#15](https://github.com/Arthurmyn/Pathly/pull/15), merge `1adf1e1` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-1 | Add project proposal and scope | `DIP-1-project-proposal` | `9ff73e0` | [#16](https://github.com/Arthurmyn/Pathly/pull/16), merge `6a742eb` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-4 | Add evidence and requirement change log | `DIP-4-evidence-log` | `8803f2c` | [#17](https://github.com/Arthurmyn/Pathly/pull/17), merge `8eede35` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Dinara Medeubek | DIP-18 | Add contribution log | `DIP-18-contribution-log` | `8b65613` | [#18](https://github.com/Arthurmyn/Pathly/pull/18), merge `aafd35a` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-27 | Add registration, login and JWT authentication | `DIP-27-auth-register-login-jwt` | `641fdfe` | [#28](https://github.com/Arthurmyn/Pathly/pull/28), merge `a8468f3` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-28 | Add role-based access control and endpoint guards | `DIP-28-role-based-access-control` | `d3e29ad` | [#29](https://github.com/Arthurmyn/Pathly/pull/29), merge `588399e` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-29 | Dip 29 requirement deadline domain models | `DIP-29-requirement-deadline-domain-models` | `1dddc78`, `ae49414` | [#30](https://github.com/Arthurmyn/Pathly/pull/30), merge `e907407` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-33 | Add administrator API for verification queues and status changes | `DIP-33-admin-verification-queue-api` | `d8edd06` | [#34](https://github.com/Arthurmyn/Pathly/pull/34), merge `2adef38` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-34 | Add administrator API for universities, sources, programmes, … | `DIP-34-admin-catalogue-crud` | `5510a42` | [#35](https://github.com/Arthurmyn/Pathly/pull/35), merge `f504f65` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Dinara Medeubek | DIP-35 | Add the public programme catalogue API with filters | `DIP-35-programme-catalogue-api` | `2cee7da` | [#36](https://github.com/Arthurmyn/Pathly/pull/36), merge `d5ec6f5` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-09 | Dinara Medeubek | DIP-37 | Add the matching engine core with operators and value normali… | `DIP-37-matching-engine-core` | `b3f53d4` | [#38](https://github.com/Arthurmyn/Pathly/pull/38), merge `2440d23` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-10 | Dinara Medeubek | DIP-39 | Add the eligibility endpoint and the gap analysis summary | `DIP-39-eligibility-endpoint-gap-summary` | `957baa8` | [#40](https://github.com/Arthurmyn/Pathly/pull/40), merge `3c6cef4` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |

### 3.2. Pull requests of Arthur Jaxygaliyev (23)

| Date merged | Team member (commit author) | YouTrack task | Contribution (pull request title) | Branch | Commits | Pull request | Merged by (merge commit) | Reviewer | Status |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-19 | Arthur Jaxygaliyev | DIP-14 | Add development plan, pre-defense task list, site structure a… | `DIP-14-development-plan-and-task-lists` | `e094362`, `ef9e47c` | [#1](https://github.com/Arthurmyn/Pathly/pull/1), merge `bc8e6c4` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-19 | Arthur Jaxygaliyev | DIP-22 | Add runnable backend skeleton with PostgreSQL and SQL migrations | `DIP-22-runnable-skeleton` | `09d7e5c` | [#2](https://github.com/Arthurmyn/Pathly/pull/2), merge `d06b193` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-19 | Arthur Jaxygaliyev | DIP-23 | Dip 23 brand palette | `DIP-23-brand-palette` | `86f76c0`, `78c13ab`, `9d9de44`, `573917a`, `ca457be`, `a62e72f`, `540f90f`, `fbf9f64`, `c2c496f`, `0fa3823`, `312e606`, `3f82653`, `35e8f41`, `ee612bc`, `275757a` | [#3](https://github.com/Arthurmyn/Pathly/pull/3), merge `fd45eb8` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-20 | Arthur Jaxygaliyev | DIP-23 | Dip 23 brand palette | `DIP-23-brand-palette` | `3149f9c`, `1ec8f8e`, `8afe5eb`, `44f0eea`, `4cfd383` | [#4](https://github.com/Arthurmyn/Pathly/pull/4), merge `b0ed1ea` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-20 | Arthur Jaxygaliyev | DIP-23 | Remove the current demo account from the admin Users list | `DIP-23-brand-palette` | `5a65efd` | [#5](https://github.com/Arthurmyn/Pathly/pull/5), merge `42fb7d8` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-20 | Arthur Jaxygaliyev | DIP-23 | Remove mock accounts from the admin Users page | `DIP-23-brand-palette` | `b2f5055` | [#6](https://github.com/Arthurmyn/Pathly/pull/6), merge `eaaa1d0` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-21 | Arthur Jaxygaliyev | DIP-23 | Dip 23 brand palette | `DIP-23-brand-palette` | `d536602`, `b909c52` | [#7](https://github.com/Arthurmyn/Pathly/pull/7), merge `6d97cb0` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-23 | Arthur Jaxygaliyev | DIP-15 | Dip 15 repository cleanup | `DIP-15-repository-cleanup` | `be18fd7`, `8333de8`, `c531fd3`, `d0f830f`, `9d62364`, `d6c5b3e`, `a8dc472`, `5515aa4`, `b98eb7f`, `ed478e6`, `2270ef2`, `08fde27` | [#8](https://github.com/Arthurmyn/Pathly/pull/8), merge `2e671e3` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-23 | Arthur Jaxygaliyev | DIP-15 | Clean up the repository structure and rewrite the README | `DIP-15-repository-cleanup` | `197ef0c` | [#9](https://github.com/Arthurmyn/Pathly/pull/9), merge `700370a` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Arthur Jaxygaliyev | DIP-7 | Add technology comparison, restore ADR-0001 and update the doc… | `DIP-7-technology-comparison-adr` | `e39b6b6` | [#19](https://github.com/Arthurmyn/Pathly/pull/19), merge `2c10d51` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Arthur Jaxygaliyev | DIP-8 | Architecture description and the three required diagrams | `DIP-8-diagram-exports` | `58a1a61` | [#21](https://github.com/Arthurmyn/Pathly/pull/21), merge `464a387` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Arthur Jaxygaliyev | DIP-9 | Add ERD, activity and sequence diagrams with SVG and PNG exports | `DIP-9-erd-activity-sequence` | `6229c94` | [#22](https://github.com/Arthurmyn/Pathly/pull/22), merge `530e854` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Arthur Jaxygaliyev | DIP-10 | Add architecture description with alignment table and open co… | `DIP-10-architecture-description` | `66761e7` | [#23](https://github.com/Arthurmyn/Pathly/pull/23), merge `af43ebd` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-10-24 | Arthur Jaxygaliyev | DIP-10 | Update the README with the current documents. | `DIP-10-readme-links` | `45fe0ef` | [#24](https://github.com/Arthurmyn/Pathly/pull/24), merge `af8b99c` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-24 | Add migrations for sources, programmes, requirements and dead… | `DIP-24-requirements-migrations` | `8a50b26` | [#25](https://github.com/Arthurmyn/Pathly/pull/25), merge `6bde81d` | Dinara Medeubek | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-25 | Add migrations for users, profiles, applications, eligibility… | `DIP-25-applicant-schema-migrations` | `17b3fea` | [#26](https://github.com/Arthurmyn/Pathly/pull/26), merge `9fe2959` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-26 | Add migrations for the verification log and knowledge chunks … | `DIP-26-verification-log-knowledge-chunks` | `a662bfa` | [#27](https://github.com/Arthurmyn/Pathly/pull/27), merge `4d2813c` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-30 | Add the verification service with status transitions and log | `DIP-30-verification-service` | `1e9671d` | [#31](https://github.com/Arthurmyn/Pathly/pull/31), merge `f2f3bea` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-31 | Add the daily freshness job for automatic Stale and source ch… | `DIP-31-stale-job-source-check` | `ab24c0f` | [#32](https://github.com/Arthurmyn/Pathly/pull/32), merge `8213e31` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-32 | Add the source archive with snapshots and content hashes | `DIP-32-source-archive-snapshots` | `b8980f6` | [#33](https://github.com/Arthurmyn/Pathly/pull/33), merge `723f61b` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-08 | Arthur Jaxygaliyev | DIP-36 | Add the applicant profile API with eligibility recomputation | `DIP-36-applicant-profile-api` | `3c51207` | [#37](https://github.com/Arthurmyn/Pathly/pull/37), merge `81649c3` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-10 | Arthur Jaxygaliyev | DIP-38 | Add the matching engine test catalogue with boundary and prop… | `DIP-38-matching-engine-tests` | `0eac97a` | [#39](https://github.com/Arthurmyn/Pathly/pull/39), merge `a7e218e` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |
| 2026-12-10 | Arthur Jaxygaliyev | DIP-40 | Add the roadmap generator with dependencies and deadline check | `DIP-40-roadmap-generator` | `d568a64` | [#41](https://github.com/Arthurmyn/Pathly/pull/41), merge `5738efa` | Arthur Jaxygaliyev (GitHub Arthurrmyn) | Not recorded in Git; see the pull request page | Merged |

Pull requests #20 and #42 exist on GitHub but are not merged into the `pa2` history, so they are not listed. Pull request #25 (Arthur Jaxygaliyev) was merged by Dinara Medeubek.

## 4. Review and Merge Evidence

For each contribution, we record:

1. The corresponding YouTrack task ID and link.
2. The Git branch used to implement the task.
3. The commit hash and commit message.
4. The GitHub pull request link.
5. The name of the team member who reviewed the changes.
6. The review outcome and merge status.

A pull request is recorded as merged only after its status has been confirmed on GitHub. We do not claim ownership of work without verifiable evidence.

## 5. Contribution Verification Rules

- Each task should have a clearly identifiable branch and relevant commits.
- Commit messages should reference the corresponding YouTrack task.
- Pull requests should explain the changes and how they were checked.
- Team members should review each other's changes before merging.
- The contribution log should be updated when tasks are reviewed and merged.
- Dates, commit hashes, pull request URLs, reviewers, and statuses must be verified using GitHub and YouTrack.
- Contributions should reflect the work actually completed by each team member.

## 6. Current Status

Section 3 lists every merged pull request up to tag `pa2` with branch, commits, author and merger, checked against the Git history on 16 Dec 2026. Open: the reviewer of each pull request (GitHub review data) and the YouTrack cards of the planned tasks marked "new" in [requirements/backlog.md](requirements/backlog.md).

Before final submission, we will complete the tracking table using actual project records and ensure that no contribution is reported as reviewed or merged without supporting evidence.