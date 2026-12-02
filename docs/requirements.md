# Requirements - Riverside Medical Centre

Source: supplied CPS7003 assessment brief, pages 3-10.
Target: cover cumulative Pass, Merit and Distinction requirements, without guaranteeing a grade.

## Required functionality
| ID | Requirement | Planned evidence |
| --- | --- | --- |
| F01 | Patient identifiers, names, contact details, birth dates and registration information. | CRUD examples and input checks. |
| F02 | Healthcare professional identifiers, names, roles and specialisms. | Staff records and relationship checks. |
| F03 | Service types offered by the centre. | Service management and appointment links. |
| F04 | Appointment patient, professional, service, date/time and status. | Booking, viewing, updating and cancellation workflows. |
| F05 | Appointment outcomes, administrative notes and follow-up information. | Linked appointment records. |
| F06 | CRUD operations for relevant entities. | Actual operation inputs and results. |
| F07 | JOINs, filtering, sorting, aggregates, GROUP BY and HAVING where appropriate. | SQL statements and representative actual results. |
| F08 | Appropriate advanced queries and useful summaries. | Query explanations and results. |
| F09 | Authorised access to records and operations. | Allowed and denied access tests. |

## Proposed assumptions - to refine during design
These are our proposals, not explicit requirements quoted from the brief.
- Each appointment links one patient, one professional and one service.
- Active appointments for a professional cannot overlap. Define duration and active statuses during design.
- Proposed statuses: booked, completed and cancelled; define allowed transitions.
- Preserve cancelled appointment history by default.
- Protect records referenced by appointment history from accidental destructive deletion; decide exact deletion policy during design.
- Staff login and role-based permissions; define the permissions matrix before implementation.
- All sample records and contact details are synthetic.

## Architecture and quality
- Relational design, appropriate normalisation, primary keys and foreign keys.
- Functional Python application with SQLite storage.
- Dedicated data access layer separated from application logic.
- Four layers: database, data access, business logic and presentation.
- Constraints, validation, error handling and data integrity.
- Suitable security controls and healthcare privacy evaluation.
- Evaluate and implement appropriate performance optimisation with measurements.
- Genuine incremental Git history throughout development.

## Planned phases
1. Requirements and project foundation.
2. Database design, ER diagram and normalisation.
3. SQLite implementation, constraints and synthetic data.
4. Data access layer and CRUD.
5. Business rules, validation and security.
6. HTML and Tailwind interface.
7. SQL queries and administrative summaries.
8. Consolidated testing and measured performance improvements.
9. Report, evaluation and submission packaging.

Explain each step before implementing it. Collect evidence throughout, and run relevant checks as features are implemented.

## Report and submission checklist
- [ ] Introduction, requirements and justified assumptions.
- [ ] ER diagram, tables, relationships, keys and normalisation.
- [ ] Implementation, CRUD/SQL examples, data access and architecture.
- [ ] Test inputs, expected outcomes and actual results, including invalid cases.
- [ ] Git history and significant development refinements.
- [ ] Critical evaluation: integrity, security, privacy and performance.
- [ ] Compare relational databases with alternatives, including NoSQL.
- [ ] Limitations and justified future improvements.
- [ ] Academic/professional references in the University's required style; confirm the exact style before report authoring.
- [ ] Report PDF of no more than 3,000 words, separate from ZIP.
- [ ] Runnable software ZIP with verified setup instructions.
- [ ] Submit by 11 December 2026; confirm exact time on Moodle.

## Foundation status
- [x] Requirements and proposed assumptions documented.
- [x] HTML and Tailwind recorded as frontend choices.
- [x] Initial project folders created.
- [x] Git initialisation and first meaningful commit (59ae498).
- [x] Private GitHub repository connection and first push verified.

Core schema, security migration, CRUD, booking business rules and HTML/Tailwind screens are implemented. Administrative reports now cover F07/F08; see reporting.md and actual query/test evidence. Performance evaluation and report/submission packaging remain.

## Database design
See [database-design.md](database-design.md) for exact fields, constraints, business rules and normalisation, and [er-diagram.mmd](er-diagram.mmd) for editable Mermaid source. These decisions refine the initial proposals. The schema is implemented; see sqlite-implementation.md for scope and evidence/sqlite-constraint-results.md for actual verification results.

## Phase 7 query coverage
- [x] JOINs, filtering and sorting with actual execution evidence.
- [x] COUNT/SUM/AVG/MIN/MAX, GROUP BY and meaningful HAVING.
- [x] Advanced CTE/window and correlated queries behind the data access layer.
- [x] Report filter validation, role checks and expected-versus-actual tests.

See [reporting.md](reporting.md), queries/report_*.sql and evidence/reports-results.json. Submission checkboxes above refer to the final report/package, which are still outstanding.

## Phase 8 performance and verification
- [x] Measure candidate/final indexes on identical synthetic datasets.
- [x] Save raw timings, EXPLAIN QUERY PLAN, result-equivalence and storage evidence.
- [x] Implement justified indexes and bounded HTML reads.
- [x] Exercise indexed booking, lock errors and three-role workflow in final regression.

See performance-and-testing.md and evidence/clean-start-verification.json. Final report, references, evaluation narrative and submission ZIP remain for phase 9.
