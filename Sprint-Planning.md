# Sprint Planning XXX

## Sprint Information

- **Sprint / Milestone:** Milestone 1
- **Sprint dates:** 2026-10-05 to 2026-10-16
- **Planning meeting date:** 2026-10-05
- **Facilitator:** Yug Gullapalli

### Team Members

- [ ] Flower Meadows
- [ ] Gabriel Dantes
- [ ] Tanay Desai
- [ ] Yug Gullapalli

---

## 1. Sprint Goal

> What should the team have working by the end of this sprint?

**Sprint Goal:**

The team will have the third milestone finished by the end. That more specifically being the order lifecycle, delivery management, and reporting. While strengthening checkout reliability, historical integrity, failure handling, testing, refactoring, documentation, and reproducibility.

---

## 2. Sprint Backlog

Select the user stories that the team commits to working on during this sprint.

| Story Number | User Story | Priority | Description | Dependencies |
|---|---|------|-----------|---|
| #5 |E | High  | Customer can see order Details  | E1, E2 |   
| #5 |E1| High  | Customer can check delivery progress  |  |
| #5 |E2| Medium| Customer can check past orders  |  |   
| #6 |F| Medium| Restaurant can update food status  |  |   
| #7 |G | High  | Driver can see orders | D1, D2, D3, D4 |
| #7 |G1| Medium| Driver assigned orders | |
| #7 |G2| Medium| Driver can update when delivered order | |

> **Important:** Primary ownership means that the student is responsible for coordinating the work. It does not mean that the student works alone or that other team members cannot contribute.

---

### Integration Plan

<!-- Describe how the team will integrate the work during the sprint. -->

Yug will manage coordination and help for any impending components. Meadow will manage the Kanban and authentication along with testing. Tanay will handle any inconsistencies, leverage backend tools and persistence. Gabriel will work on delivery management and driver systems. Rest of the work will be done by the team together whenever need be

---

## 5. Risks and Potential Blockers

Identify anything that could prevent the team from achieving the sprint goal.

| Risk / Blocker | Impact | Planned Action | Owner |
|---|---|---|---|
| Code Readability | Code can be hard to read/understand, making using endpoints difficult | refactoring code, specifically lots of duplicate and dead code | Tanay |
|Endpoint Testing  | Certain endpoints werent functioning and eliminated service logic | Improved logic and added more methods post refactoring, Resolved endpoint quality |Tanay |
| Team Neglect | No communication from team members can lead to severe work mismatch that will set back the entire team | Constantly reach out to people asking for updates | Gabriel |

---

## 6. Definition of Done

For work to be considered **DONE**, the team agrees that it must satisfy the following:

- [x] Requirements/acceptance criteria are satisfied.
- [x] Business logic is implemented in the appropriate service layer.
- [x] Persistence is handled through the repository layer.
- [x] Appropriate unit tests are included.
- [x] Appropriate integration/API tests are included.
- [x] Tests pass.
- [x] Code has been reviewed by at least one teammate.
- [x] Review feedback has been addressed.
- [x] Documentation has been updated where necessary.
- [x] The change is integrated into the team's working version.
- [x] No known critical defects remain.

---

## 7. Sprint Commitment

Before ending the meeting, each team member should confirm their understanding of the sprint plan.

| Team Member | Initial Responsibilities | Confirmed |
|---|---|---|
|Flower Meadows |Documentation, Coordination, updating Github | x |
|Gabriel Dantes |Delivery system implementation, Task review, Backend review | x |
|Tanay Desai |Authorization, Making reports, Persistence handling and Docker guidance  | x  |
|Yug Gullapalli | | |

---

## Meeting Notes