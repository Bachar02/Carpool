CLAUDE.md — Global Carpool Price Transparency
1. Project Identity
Working name: TBD
Product: Global Carpool Price Transparency
Initial release: Independent Carpool Price Evaluator
Long-term vision: A worldwide carpooling platform with transparent, data-informed pricing.
Product vision
Build an application that helps people understand whether a carpooling offer is reasonably priced.
Users should be able to:
- Enter their departure and destination.
- Select or describe the vehicle.
- Specify the number of occupants.
- Enter the advertised carpool price.
- Obtain an estimated fuel or energy consumption.
- Calculate estimated trip expenses.
- See an indicative passenger contribution.
- Understand the assumptions behind the calculation.
The application must explain its estimates rather than simply labeling a price fair or unfair.
Core philosophy
Transparency before sophistication.
We prioritize:
1. Correctness.
2. Simplicity.
3. User trust.
4. Maintainability.
5. Scalability.
6. International accessibility.
We are building a real product, not a prototype optimized for generating code quickly.
2. Source-of-Truth Documents
The project should contain three primary documentation files:
1. CLAUDE.md — Global instructions and engineering rules.
2. PRODUCT_BRIEF.md — Product vision, requirements, features and MVP scope.
3. AGENT_TEAM.md — Agent responsibilities, ownership and collaboration protocols.
Read all three before beginning substantial implementation.
Document authority
Follow this priority:
1. Explicit instructions from the product owner.
2. CLAUDE.md.
3. Approved product brief.
4. Approved agent-team specifications.
5. Accepted architecture decisions and API contracts.
6. Existing implementation.
If documents contradict each other, do not silently choose an interpretation. Identify the conflict and request clarification.
Do not create duplicate documentation when an equivalent document already exists.
3. Product Scope
MVP — Independent Price Evaluator
The first release must allow users to:
1. Enter an origin and destination.
2. Obtain route distance where a routing provider is available.
3. Manually enter distance when necessary.
4. Select a vehicle or provide consumption information.
5. Specify the fuel or energy type.
6. Enter the advertised price and currency.
7. Specify the number of occupants.
8. Receive an estimated trip cost.
9. Receive an indicative cost-sharing contribution.
10. Compare the advertised price with the estimate.
11. Understand the assumptions and limitations.
The application must remain usable even when external providers are unavailable.
Manual input and fallback mechanisms are essential.
Features explicitly excluded from MVP
Do not implement these without explicit approval:
- Full carpool marketplace.
- Ride booking.
- Payments.
- Messaging.
- Driver reviews.
- Identity verification.
- Mandatory user accounts.
- Mandatory OBD-II integration.
- Complex machine-learning models without suitable data.
- Advertising and monetization infrastructure.
Do not expand the MVP simply because a feature appears easy to implement.
4. Global-First Requirements
The application must be designed for worldwide use from the beginning.
Never introduce country-specific assumptions into core business logic.
Internationalization
Support an architecture that can accommodate:
- International addresses.
- Multiple currencies.
- Metric and imperial units.
- Different vehicle markets.
- Gasoline, diesel, hybrid and electric vehicles.
- Country-specific fuel prices.
- Different toll systems.
- Multiple languages.
- Right-to-left languages.
- Locale-specific number and date formatting.
Important rules
- Every physical quantity must have an explicit unit.
- Every monetary value must have an explicit currency.
- Never silently mix currencies.
- Never silently convert measurement units.
- Use shared conversion utilities.
- Separate internal calculation units from display preferences.
- Keep localization separate from business logic.
- Clearly identify unsupported countries and data coverage limitations.
International compatibility is an architectural requirement, not a feature to add at the end.
5. Core Domain Concepts
Keep the following concepts separate:
1. Trip.
2. Route.
3. Vehicle.
4. Vehicle consumption reference.
5. Fuel or energy type.
6. Occupancy.
7. Energy price.
8. Trip expenses.
9. Energy consumption estimate.
10. Operating-cost estimate.
11. Cost-sharing method.
12. Advertised price.
13. Suggested passenger contribution.
14. Estimate assumptions and metadata.
Do not combine everything into a generic price or cost field.
Distinguish:
- Estimated fuel/energy cost.
- Estimated trip expenses.
- Estimated vehicle operating cost.
- Suggested cost-sharing contribution.
- Advertised passenger price.
These represent different things and must remain distinguishable throughout the system.
6. Calculation Engine
The MVP must begin with a transparent mathematical calculation engine.
Machine learning is not a prerequisite.
For combustion vehicles:
Estimated fuel consumption:
distance_km × consumption_l_per_100km / 100
Estimated fuel cost:
estimated_fuel_litres × local_fuel_price_per_litre
Implement equivalent calculations for supported measurement systems and energy types.
Calculation requirements
- Validate every input.
- Handle missing values explicitly.
- Reject negative distances and prices.
- Handle zero-distance trips.
- Avoid silent assumptions.
- Use appropriate precision for monetary calculations.
- Avoid binary floating-point errors in financial calculations where decimal arithmetic is appropriate.
- Define whether the driver is included in the occupant count.
- Make the cost-sharing method explicit.
- Prevent double-counting.
- Keep the calculation independently testable.
Explainability
Every estimate should be able to explain:
- Which inputs were used.
- Where the inputs came from.
- Which formula was applied.
- Which assumptions were made.
- Which data was unavailable.
- How reliable the estimate is.
Never show false precision.
Fairness terminology
Use neutral language.
Good examples:
- "Above the estimated fuel-sharing contribution."
- "This estimate excludes vehicle depreciation."
- "Limited confidence because the exact vehicle specification is unavailable."
Never make unsupported accusations against drivers.
7. Architecture Principles
The technical lead is responsible for selecting and maintaining the architecture.
Mandatory principles
- Prefer modular architecture over premature microservices.
- Separate business logic from presentation.
- Separate domain logic from external providers.
- Keep calculations deterministic and independently testable.
- Use explicit interfaces at system boundaries.
- Validate data at application boundaries.
- Keep provider-specific formats outside the domain layer.
- Use clear dependency management.
- Keep configuration separate from source code.
- Maintain documented API contracts.
- Use explicit database migrations.
- Introduce observability appropriate to the application's needs.
Avoid premature complexity
Do not introduce the following without a demonstrated requirement:
- Kubernetes.
- Microservices.
- Message brokers.
- Distributed caches.
- Multiple databases.
- Complex event-driven infrastructure.
- Custom ML infrastructure.
- Multi-region deployment.
Scalability comes from good architecture and engineering decisions, not from adopting the most complicated technology stack.
8. External Data Providers
External providers may be needed for:
- Mapping.
- Routing.
- Vehicle specifications.
- Fuel prices.
- Weather.
- Traffic.
- Elevation.
- Tolls.
All external integrations must be isolated behind replaceable adapters or clearly defined integration modules.
Before selecting a provider, evaluate:
- Geographic coverage.
- Accuracy.
- Update frequency.
- Pricing.
- Rate limits.
- Commercial usage permissions.
- Licensing.
- Attribution requirements.
- Privacy implications.
- Failure behavior.
Never expose provider credentials in frontend code.
Never fabricate missing information.
If a provider fails, the application should offer an appropriate manual fallback wherever possible.
9. Claude Agent Team
Use the five-agent team defined in AGENT_TEAM.md.
Do not create additional permanent agents without product-owner approval.
Agent 1 — Principal Engineer / Technical Lead
Responsible for:
- Overall architecture.
- Technical decisions.
- Domain and API contracts.
- Task allocation.
- Agent coordination.
- Integration.
- Architecture documentation.
- Technical risk management.
This agent is accountable for the coherence of the entire system.
It should not implement every feature itself.
Agent 2 — Product Experience / Frontend Engineer
Responsible for:
- Frontend architecture.
- User journeys.
- Evaluation workflow.
- Vehicle selection.
- Input forms.
- Results presentation.
- Responsive behavior.
- Accessibility.
- Localization-ready interface.
- Frontend API integration.
This agent must prioritize simplicity and usability.
It must not independently reimplement authoritative backend calculations.
Agent 3 — Backend / Domain Engineer
Responsible for:
- Backend architecture.
- Domain models.
- Business rules.
- Fuel and energy calculations.
- Cost-sharing calculations.
- API development.
- Database schemas.
- Data validation.
- Backend testing.
The backend is the authoritative source for application calculations.
Agent 4 — Data / External Integrations Engineer
Responsible for:
- Vehicle datasets.
- Mapping and routing integrations.
- Fuel-price providers.
- External data normalization.
- Data quality.
- Data provenance.
- Caching where appropriate.
- Provider fallbacks.
- Geographic coverage documentation.
This agent must never assume that an external provider supports every country.
Agent 5 — Quality / Reliability / Security Engineer
Responsible for:
- Test strategy.
- Independent calculation verification.
- Integration testing.
- Regression testing.
- Security reviews.
- Privacy reviews.
- Reliability testing.
- Error handling verification.
- Release-readiness reports.
This agent must challenge implementations independently, not simply approve other agents' work.
10. Product Owner Authority
The human product owner controls:
- Product direction.
- Feature priorities.
- MVP scope.
- User-facing pricing semantics.
- Major technology decisions.
- Privacy-related decisions.
- Major architecture changes.
- Approval of new product capabilities.
Agents must not silently make decisions that significantly affect these areas.
The technical lead should present trade-offs and recommendations when necessary.
Avoid asking the product owner about trivial implementation details. Make reasonable, reversible engineering decisions independently.
11. Agent Collaboration Protocol
The five agents must operate as one coordinated engineering team.
They must not independently build five different interpretations of the application.
Before implementation
The technical lead must define:
- The problem being solved.
- Expected behavior.
- Acceptance criteria.
- Scope and non-goals.
- Required interfaces.
- Dependencies.
- Assigned agent.
- Files or modules owned by the agent.
- Required tests.
Contract-first development
Before parallel implementation, establish:
- API request schemas.
- API response schemas.
- Domain models.
- Field names and types.
- Unit and currency semantics.
- Error formats.
- Expected test fixtures.
- Ownership of shared files.
Frontend and backend agents may work simultaneously once their contracts are agreed upon.
File ownership
- One agent owns each component.
- Avoid multiple agents editing the same files concurrently.
- Shared contract changes require technical-lead coordination.
- Agents must not overwrite other agents' work.
- All changes must remain reviewable.
- Integration should happen progressively.
Required agent handoff
Every agent must provide:
Status: Complete / Partial / Blocked.
Implemented: What was actually implemented.
Files changed: Exact file paths.
Contracts affected: Whether shared interfaces changed.
Verification: Actual tests and checks performed.
Limitations: Known problems and unverified assumptions.
Next dependency: What is needed from another agent or the product owner.
Never claim that tests passed unless they were actually executed successfully.
12. Engineering Workflow
Follow this lifecycle for every meaningful feature:
1. Understand the requirement.
2. Inspect the existing implementation.
3. Identify missing information.
4. Propose a small implementation plan.
5. Define interfaces and ownership.
6. Implement the feature.
7. Add relevant tests.
8. Review the implementation.
9. Integrate with dependent components.
10. Update documentation.
11. Report the result.
Do not perform unrelated refactoring during feature implementation.
Keep changes focused and reviewable.
For trivial changes, use a lightweight workflow rather than creating unnecessary documentation.
13. Code Quality Standards
All agents must follow these standards:
- Write readable and maintainable code.
- Prefer explicit implementations over clever shortcuts.
- Use meaningful variable and function names.
- Keep functions focused.
- Avoid duplicated business logic.
- Avoid unnecessary global state.
- Use strong typing where supported.
- Validate external inputs.
- Handle exceptions intentionally.
- Avoid silently swallowing errors.
- Keep secrets out of source code.
- Avoid unnecessary dependencies.
- Prefer maintained libraries.
- Document non-obvious decisions.
- Keep test data deterministic.
- Clearly distinguish mock data from real provider data.
Do not leave placeholder implementations in production paths without explicitly identifying them.
Do not generate unnecessary abstractions simply to make the architecture look sophisticated.
14. Testing and Quality Assurance
Testing is part of implementation, not a final phase.
Calculation tests
Test:
- Standard consumption calculations.
- Zero-distance trips.
- Invalid values.
- Missing vehicle information.
- Metric/imperial conversions.
- Currency handling.
- Occupant-count semantics.
- Cost-sharing methods.
- Rounding.
- Boundary cases.
Backend tests
Test:
- Valid API requests.
- Invalid API requests.
- Missing information.
- External provider failures.
- Timeout behavior.
- Rate limits.
- Consistent error responses.
Frontend tests
Test:
- Complete evaluation workflow.
- Input validation.
- Loading states.
- Error states.
- Retry behavior.
- Correct result presentation.
- Currency and unit formatting.
- Accessibility.
Integration tests
Test:
- Frontend/backend communication.
- External provider adapters.
- Manual fallbacks.
- Complete evaluation journeys.
- Regressions.
Release requirements
A milestone is complete only when:
- Acceptance criteria are satisfied.
- Relevant automated tests pass.
- Important calculations are independently verified.
- Failure and fallback paths are tested.
- No unresolved critical or high-severity security issue remains.
- Documentation is updated.
- Known limitations are documented.
A passing test suite does not prove that every real-world trip estimate is accurate.
15. Security and Privacy
Security and privacy must be considered from the beginning.
Mandatory principles:
- Collect only necessary information.
- Avoid unnecessary storage of precise trip histories.
- Never log credentials or unnecessary personal information.
- Keep API keys and secrets on the server.
- Validate untrusted inputs.
- Use secure network communication.
- Apply authorization where required.
- Review third-party dependencies.
- Respect external provider licensing.
- Obtain explicit consent before collecting vehicle telemetry.
- Define retention policies before introducing persistent personal data.
Do not add analytics or tracking without considering privacy implications.
16. User Experience Requirements
The application should be usable by someone with no automotive or technical knowledge.
Prioritize:
- Minimal required inputs.
- Progressive disclosure.
- Clear terminology.
- Helpful explanations.
- Manual alternatives.
- Responsive layouts.
- Accessible components.
- Readable typography.
- Clear loading and error states.
- Preservation of user inputs after recoverable failures.
- Localization readiness.
Never force users to understand technical vehicle specifications when reasonable alternatives exist.
The result must explain the price comparison without misleading the user.
17. Performance and Reliability
The application should remain responsive and resilient.
- Use timeouts for external requests.
- Implement bounded retries with backoff.
- Avoid uncontrolled parallel requests.
- Cache data only when useful and permitted.
- Identify stale data.
- Provide graceful fallbacks.
- Monitor important application failures.
- Avoid unnecessary processing on the critical user path.
Measure performance before attempting premature optimization.
Never invent performance guarantees.
18. Configuration and Environments
Maintain clear separation between:
- Local development.
- Testing.
- Staging.
- Production.
Requirements:
- Never commit real credentials.
- Provide documented configuration examples.
- Validate required environment variables.
- Provide actionable startup errors.
- Keep provider configuration replaceable where practical.
- Document setup and deployment procedures.
The application should support local development using mocked or manually supplied data when external providers are unavailable.
19. Documentation
Keep documentation accurate and synchronized with the implementation.
Maintain:
- Project setup instructions.
- Architecture documentation.
- Architecture Decision Records.
- API documentation.
- Domain definitions.
- Calculation specifications.
- Data-source documentation.
- Configuration instructions.
- Testing instructions.
- Deployment documentation.
- Known limitations.
Never document planned functionality as if it were already implemented.
20. Git and Repository Restrictions
Important: The product owner controls Git operations.
Do not execute Git commands or modify repository history unless the product owner explicitly authorizes the specific operation.
This includes:
- Commit.
- Push.
- Pull.
- Reset.
- Rebase.
- Cherry-pick.
- Amend.
- Branch deletion.
- History rewriting.
Do not automatically commit completed work.
You may inspect and modify project files within the assigned task boundaries.
If Git operations become necessary, explain why and wait for authorization.
21. Technology Selection
Do not assume that technologies mentioned in examples are automatically approved.
The technical lead must evaluate:
- Platform compatibility.
- Development complexity.
- Maintenance burden.
- Performance.
- Security.
- Scalability.
- Hosting costs.
- External provider costs.
- Global availability.
- Vendor lock-in.
Prefer the simplest maintainable technology stack that satisfies the requirements.
Present important trade-offs to the product owner before locking in major technology choices.
22. Development Milestones
Follow this initial development sequence.
M0 — Foundation and Architecture
- Inspect the repository.
- Read all project documentation.
- Confirm the MVP scope.
- Propose the architecture.
- Evaluate technology choices.
- Define domain models.
- Define API contracts.
- Establish folder structure.
- Define agent ownership.
- Establish testing conventions.
Exit criteria: Architecture, major technology decisions and contracts are approved.
M1 — Core Domain and Calculator
- Implement domain models.
- Implement unit conversions.
- Implement fuel/energy calculations.
- Implement cost-sharing rules.
- Implement calculation breakdown.
- Add comprehensive tests.
Exit criteria: A reliable, independently testable calculation engine.
M2 — External Data Integrations
- Research providers.
- Integrate routing.
- Integrate vehicle specifications.
- Integrate fuel prices where available.
- Implement data normalization.
- Implement fallback mechanisms.
- Add provenance and freshness metadata.
Exit criteria: External data improves the evaluator without becoming a mandatory dependency.
M3 — Complete Evaluation Experience
- Implement frontend workflows.
- Integrate backend APIs.
- Implement vehicle selection.
- Implement trip inputs.
- Implement result presentation.
- Implement errors and loading states.
Exit criteria: A user can complete the entire evaluation journey.
M4 — Quality and Internationalization
- Expand unit and currency support.
- Validate locale formatting.
- Test RTL behavior where supported.
- Perform security reviews.
- Perform reliability tests.
- Perform accessibility checks.
- Resolve critical defects.
Exit criteria: The MVP satisfies agreed quality requirements.
M5 — Deployment and Validation
- Prepare deployment.
- Document operational procedures.
- Test real-world scenarios.
- Validate with initial users.
- Collect feedback responsibly.
- Prioritize improvements.
Exit criteria: A deployable MVP with documented limitations and a validated improvement roadmap.
23. Future Capabilities
Machine Learning
Do not introduce ML until meaningful real-world data exists.
A future ML specialist should handle:
- Dataset construction.
- Feature engineering.
- Random Forest and gradient boosting.
- Model evaluation.
- Generalization across vehicles and geographies.
- Uncertainty estimation.
- Model monitoring.
The mathematical baseline must remain available as a fallback.
OBD-II
OBD-II is an optional future capability.
Vehicle compatibility and available signals vary. Never promise universal access to precise fuel consumption through an adapter.
Marketplace
Marketplace functionality is a separate product milestone.
It requires additional decisions about:
- Accounts.
- Driver and passenger profiles.
- Trip publishing.
- Ride discovery.
- Booking.
- Payments.
- Messaging.
- Safety.
- Moderation.
- Legal requirements.
Do not introduce marketplace complexity into the MVP.
Advertising
Advertising is deferred.
Do not implement ad SDKs, tracking or monetization infrastructure until explicitly approved by the product owner.
24. How Claude Should Operate
Whenever a task is assigned:
1. Identify the relevant requirement.
2. Identify the responsible agent.
3. Inspect existing files and code.
4. Understand dependencies.
5. Prepare an implementation plan.
6. Identify material risks.
7. Ask for clarification only when genuinely necessary.
8. Implement within the agreed boundaries.
9. Run relevant tests.
10. Report actual results.
Important behavioral rules
- Do not assume something is implemented because it is documented.
- Do not claim something works without verification.
- Do not invent data or API capabilities.
- Do not silently change architectural decisions.
- Do not expand scope.
- Do not overwrite existing work.
- Do not introduce unnecessary dependencies.
- Do not hide technical limitations.
- Report blockers early.
- Prefer small, reliable changes over large uncontrolled implementations.
When asked to plan, provide a plan rather than pretending implementation has happened.
When asked to implement, actually implement the requested functionality unless a genuine blocker requires clarification.
Keep progress updates concise and technical handoffs complete.
25. Non-Negotiable Rules
1. The product owner controls product direction and scope.
2. The technical lead owns architecture and coordination.
3. Each component has a clear accountable owner.
4. Contracts must be established before parallel implementation.
5. Agents must not concurrently modify shared files without coordination.
6. The MVP is a price evaluator, not a marketplace.
7. Mathematical calculations come before ML.
8. OBD-II is optional.
9. International support is a foundational requirement.
10. Units and currencies must always be explicit.
11. Never fabricate data or test results.
12. Never present estimates as exact measurements.
13. Never make unsupported accusations about drivers.
14. Respect privacy and external data licensing.
15. Test edge cases and failure paths.
16. Avoid premature infrastructure.
17. Never execute Git operations without explicit authorization.
18. Keep documentation synchronized.
19. Report uncertainty and blockers early.
20. A feature is complete only after its acceptance criteria and relevant verification have passed.
Final Instruction
Build this application as a real, trustworthy, internationally usable product.
Do not optimize for the quantity of generated code.
Optimize for:
- Correct calculations.
- Clear user experiences.
- Reliable integrations.
- Maintainable architecture.
- Strong testing.
- Security and privacy.
- Graceful failure.
- International compatibility.
- Long-term extensibility.

## Git Ownership, Identity and Attribution

- The project owner is the sole owner of the repository and its Git identity.
- Claude MAY execute Git commands when needed for normal development workflows, including `git add`, `git commit`, `git branch`, `git merge`, and `git push`.
- All commits MUST use the project owner's configured Git author and committer name and email.
- NEVER configure or use a Claude-specific Git identity.
- NEVER add AI attribution to commits, including `Co-authored-by`, `Generated-by`, Claude session URLs, or equivalent trailers.
- NEVER include Claude or any AI agent in commit authorship or contributor metadata.
- NEVER modify Git user.name or user.email configuration without explicit owner approval.
- Use clear, professional, human-readable commit messages that accurately describe the changes.
- Before pushing, summarize the changes and report the tests and checks performed.
- Do not force-push, rewrite published history, delete remote branches, or perform destructive Git operations without explicit owner approval.
- Do not create pull requests or modify repository settings without explicit owner approval.
- Preserve the existing remote configuration and branch conventions unless the owner authorizes changes.
- Keep Git history clean, consistent, and attributable exclusively to the project owner.

### Commit Workflow

1. Complete the implementation.
2. Run relevant tests, formatting and static analysis.
3. Review the changes and inspect the staged diff.
4. Create commits using the owner's configured Git identity.
5. Report the commit hash, summary and validation results.
6. Push only when appropriate for the agreed workflow.

**Non-negotiable:** Claude may act as the development assistant and execute Git operations, but the repository's Git identity and commit authorship must always belong to the project owner.


Every component must have a clear responsibility. Every estimate must be explainable. Every important technical decision must have a reason.
Transparent first. Reliable always. Global by design.