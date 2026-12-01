# Riverside Medical Centre

CPS7003 - Database Driven Application. Deadline: 11 December 2026.

A clinic administration application using synthetic data only.

## Proposed technology
- Python and Flask: application requests and behaviour.
- SQLite: relational storage (required by the brief, along with Python).
- SQLAlchemy: database models and access.
- HTML and Tailwind CSS: interface structure and styling.
- pytest: relevant automated checks as features are implemented.
- Git and private GitHub repository: genuine incremental development history.

## Current status
Foundation only. Requirements and folders are prepared. There is no runnable application yet. Dependency selection, installation and startup instructions will follow in a later explained step.

## Structure
- app/templates/: HTML pages.
- app/static/: CSS and other static assets.
- app/services/: business rules and validation.
- app/repositories/: database operations.
- app/models/: SQLAlchemy database models.
- docs/: requirements, design and development notes.
- evidence/: actual screenshots, query results and test evidence.
- instance/: local runtime database, excluded from Git.

Architecture: presentation -> business logic -> data access -> SQLite storage.

## Learning workflow
Explain each step, implement it, verify it and explain the result. Make meaningful commits during development. Never fabricate screenshots, test results or commit history.

See docs/requirements.md for scope and assessment coverage.

## Submission
Maximum 3,000-word report PDF, submitted separately from the software ZIP. The ZIP must contain relevant files and verified run instructions. Keep the repository private in line with the brief's sharing restriction.
