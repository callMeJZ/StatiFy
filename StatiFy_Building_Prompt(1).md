# StatiFy — Coding Agent Build Plan

## 1. Project Goal

Build **StatiFy**, a web-based statistical data analysis and reporting tool for researchers.

StatiFy analyzes an existing dataset supplied by the researcher through:
- CSV import
- Excel (`.xlsx`) import
- Manual data entry

It is **not** a survey creation or response-collection platform.

### Main workflow

```text
Import / Enter Data
        ↓
Classify Variables
        ↓
Validate Data
        ↓
Select Appropriate Analysis
        ↓
Check Analysis Conditions
        ↓
Run Analysis
        ↓
Validate Result
        ↓
Visualize
        ↓
Generate Report
```

### Priority order

When there is a tradeoff, prioritize:

1. Statistical correctness
2. Data integrity
3. Analysis selection and validation
4. Security
5. Core functionality
6. Testing
7. Accessibility and usability
8. Performance
9. Visual polish

Do not compute an analysis when the variable types or required conditions make it inappropriate. Explain why instead.

---

## 2. Technology Stack

Use this stack unless a change is explicitly approved:

### Frontend
- React
- TypeScript
- Tailwind CSS

### Backend
- Python
- FastAPI

### Statistical processing
- Pandas
- NumPy
- SciPy
- Use appropriate statistical libraries only when needed for the required analyses

### Database / infrastructure
- PostgreSQL hosted on Supabase
- Supabase Auth for authentication

### Other
- Chart.js or Recharts for charts
- ReportLab for PDF generation
- SQLAlchemy for database access
- Alembic for database migrations

### Important architecture rule

The frontend must communicate only with FastAPI.

```text
React
  ↓ REST API
FastAPI
  ↓ SQLAlchemy
Supabase PostgreSQL
```

Do not let React directly query Supabase/PostgreSQL.

FastAPI is the single backend gateway and contains the application's business logic, statistical logic, validation, authorization, and report generation.

---

## 3. Architecture Rules

Keep the application as a **modular monolith**. Do not introduce microservices.

### Backend responsibilities

FastAPI handles:
- API routes
- authentication token verification
- authorization
- dataset services
- data processing
- variable classification
- analysis selection
- statistical validation
- statistical calculations
- report generation

### Separation rules

- Statistical calculations must stay in the backend.
- React must not calculate statistical results.
- The Analysis Selection module decides which analyses are compatible.
- The Validation module checks data quality and statistical conditions.
- The Statistical Engine performs the actual calculations.
- Report generation must reuse the same analysis results used by the dashboard. Do not recalculate statistics separately for PDFs.
- Only the data-access layer connects to PostgreSQL.

### Suggested project structure

```text
project/
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── services/          # FastAPI API client
│   │   ├── hooks/
│   │   ├── types/
│   │   └── utils/
│   └── tests/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── datasets/
│   │   ├── data_processing/
│   │   ├── classification/
│   │   ├── analysis_selection/
│   │   ├── validation/
│   │   ├── statistics/
│   │   ├── reports/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── db/
│   └── tests/
│
├── docs/
├── .env.example
└── README.md
```

Keep modules understandable. Do not split simple logic into many unnecessary files.

---

## 4. Database Design

Use PostgreSQL with relational integrity.

Minimum application entities:

- `User`
- `Dataset`
- `DatasetColumn`
- `DatasetRow`
- `AnalysisResult`
- `Report`

### Relationships

```text
User
 └── Datasets
      ├── DatasetColumns
      ├── DatasetRows
      └── AnalysisResults

Dataset
 └── Reports
```

Use:
- primary keys
- foreign keys
- unique constraints where appropriate
- indexes where appropriate
- timestamps
- referential integrity

The design must not contain survey-specific entities.

For raw dataset values, use a practical structured storage approach that works well with Pandas. Keep dataset metadata and analysis results relational.

---

## 5. Authentication and Authorization

Use **Supabase Auth** for login and logout.

FastAPI must verify the Supabase-issued JWT on protected requests.

Never trust a user ID sent by the frontend.

Authorization must be enforced in FastAPI:

```text
Authenticated user
        ↓
Find requested resource
        ↓
Verify resource belongs to user
        ↓
Allow or reject
```

A user must only access their own datasets, analysis results, and reports.

Use environment variables for secrets and database credentials.

---

## 6. Core Feature Scope

### 6.1 Data input

Implement:
- CSV import
- Excel import
- Manual data entry
- Dataset preview before analysis

### 6.2 Data management

Implement:
- view dataset
- edit manually entered data
- add/remove rows
- add/remove columns
- rename columns
- detect missing values
- detect invalid data
- show dataset summary

### 6.3 Variable classification

Support these variable types:
- Categorical
- Ordinal
- Numerical

The system may auto-detect types, but the user must be able to override the classification.

The final classification used by the analysis engine must always be visible.

### 6.4 Descriptive statistics

Support:
- Frequency
- Percentage
- Mean
- Median
- Mode
- Minimum
- Maximum
- Range
- Variance
- Standard deviation

Clearly document whether sample or population formulas are used.

### 6.5 Cross-tabulation and Chi-Square

Cross-tabulation:
- accepts compatible categorical/ordinal variables
- shows observed frequencies
- shows relevant percentages

Chi-Square Test of Independence:
- observed frequencies
- expected frequencies
- chi-square statistic
- degrees of freedom
- p-value
- significance level
- decision
- basic interpretation

Default significance level:

```text
α = 0.05
```

Check required conditions before running the test.

Interpretation must use association language, not causal language.

Correct:
> There is a statistically significant association between the variables.

Incorrect:
> Variable A causes Variable B.

---

## 7. Required Inferential Analyses

Implement **only** the following additional analyses.

### 7.1 One-sample t-test

Purpose:
- Compare the mean of one numerical variable with a specified/reference value.

Required checks:
- one numerical variable
- valid reference value
- appropriate sample for the test
- basic normality condition where applicable

Output:
- t-statistic
- degrees of freedom
- p-value
- mean
- reference value
- mean difference
- confidence interval where implemented
- significance level
- decision
- interpretation

### 7.2 Independent-samples t-test

Purpose:
- Compare the means of one numerical variable across exactly two independent groups.

Required checks:
- one numerical variable
- one categorical grouping variable
- exactly two groups
- independence requirement
- normality check
- variance condition

Use the appropriate t-test variant based on the variance check and clearly report which variant was used.

Output:
- group means
- mean difference
- t-statistic
- degrees of freedom
- p-value
- confidence interval
- significance level
- decision
- interpretation

If there are more than two groups, do not run the independent t-test. Recommend one-way ANOVA instead.

### 7.3 Paired-samples t-test

Purpose:
- Compare two related numerical measurements from the same or matched subjects.

Required checks:
- two numerical measurements
- paired observations
- matching/paired records
- appropriate handling of missing pairs
- normality of the paired differences

Output:
- means for both measurements
- mean difference
- t-statistic
- degrees of freedom
- p-value
- confidence interval
- significance level
- decision
- interpretation

### 7.4 One-way ANOVA

Purpose:
- Compare the mean of one numerical variable across three or more independent groups.

Required checks:
- one numerical variable
- one categorical grouping variable
- at least three groups
- independence requirement
- normality per group where applicable
- homogeneity of variance

Output:
- group summaries
- F-statistic
- degrees of freedom
- p-value
- significance level
- decision
- interpretation

When the ANOVA result is significant, support a post-hoc comparison using Tukey HSD if feasible within the project implementation.

If there are exactly two groups, recommend an independent-samples t-test instead.

### 7.5 Simple linear regression

Purpose:
- Model the relationship between one numerical predictor and one numerical outcome.

Required checks:
- one numerical predictor
- one numerical outcome
- linearity
- residual behavior / normality where applicable
- homoscedasticity
- sufficient valid observations

Categorical variables must not be silently treated as numerical predictors.

Output:
- regression coefficient(s)
- intercept
- standard errors
- R-squared
- p-value(s)
- fitted equation
- confidence intervals where implemented
- significance level
- interpretation

Interpret results as association/prediction, not causation.

---

## 8. Analysis Selection and Validation Engine

This is the main algorithmic component of StatiFy.

The engine must follow this process:

```text
Dataset
  ↓
Identify Variables
  ↓
Classify Variable Types
  ↓
Check Data Quality
  ↓
Determine Compatible Analyses
  ↓
Check Analysis Conditions
  ↓
Recommend Analysis
  ↓
Allow / Reject
  ↓
Execute Statistical Method
  ↓
Validate Result
  ↓
Return Result + Explanation
```

The engine must never blindly execute a user request.

### Example rules

```text
Categorical variable + Mean
→ Reject
→ Explain that mean is not appropriate
```

```text
Numerical variable + two independent groups
→ Independent t-test candidate
```

```text
Numerical variable + three or more independent groups
→ One-way ANOVA candidate
```

```text
Two related numerical measurements
→ Paired t-test candidate
```

```text
One numerical predictor + one numerical outcome
→ Simple linear regression candidate
```

The rules should be stored in a modular, extendable form so new analyses can be added later without rewriting the entire engine.

---

## 9. Output and Reporting

The application must provide:
- statistical tables
- charts
- statistical summary dashboard
- analysis result view
- PDF report

The PDF should contain:
- dataset name
- row and column counts
- variable classifications
- data quality summary
- statistical results
- relevant charts
- statistical decision
- basic interpretation
- significance level where applicable

The report must use the same backend-generated results shown in the application.

---

## 10. User Interface Requirements

The UI should be:
- clean
- responsive
- accessible
- professional
- easy to understand

Required accessibility basics:
- readable contrast
- visible focus states
- keyboard navigation
- proper labels
- clear validation/error messages
- accessible charts
- responsive tables
- clear loading/success/error states

### Main user flow

```text
Login
  ↓
Dashboard
  ↓
Import Dataset / Enter Data
  ↓
Dataset Preview
  ↓
Review Variable Classification
  ↓
Data Validation
  ↓
Select Variables
  ↓
System Recommends / Validates Analysis
  ↓
Run Analysis
  ↓
View Results
  ↓
View Charts
  ↓
Generate Report
```

At each step, the user should understand:
- what dataset is being analyzed
- which variables are selected
- why an analysis is recommended
- whether there are data problems
- what the result means

---

## 11. Testing Requirements

Every core statistical or business function requires tests.

Prioritize:
- unit tests for statistical functions
- unit tests for analysis-selection rules
- validation tests for invalid analyses
- integration tests for API/database workflows
- statistical accuracy tests using known reference cases

Test both valid and invalid scenarios.

Examples:
- categorical variable passed to mean → reject
- two groups → independent t-test candidate
- three groups → ANOVA candidate
- paired measurements → paired t-test candidate
- numerical predictor + numerical outcome → regression candidate

---

## 12. Four-Week Development Plan

Build in this order. Do not move to the next stage until the current stage works end-to-end.

### Week 1 — Data Management Foundation

Build:
- project setup
- Supabase PostgreSQL
- database schema and migrations
- Supabase Auth
- FastAPI authentication verification
- basic React shell
- CSV import
- Excel import
- manual data entry
- dataset preview
- basic data validation

**Week 1 deliverable:**
A user can log in, provide a dataset, store it, and inspect it.

### Week 2 — Classification and Descriptive Statistics

Build:
- variable classification
- manual classification override
- missing-value detection
- invalid-data detection
- descriptive statistics
- dataset summary

**Week 2 deliverable:**
A dataset can be classified and converted into accurate descriptive statistics.

### Week 3 — Analysis Selection, Chi-Square, and Core Inferential Tests

Build:
- analysis compatibility rules
- validation engine
- cross-tabulation
- Chi-Square
- one-sample t-test
- independent-samples t-test
- paired-samples t-test
- basic statistical result validation

**Week 3 deliverable:**
The system can recommend/reject analyses and correctly execute the completed tests.

### Week 4 — ANOVA, Regression, Reporting, and Finalization

Build:
- one-way ANOVA
- simple linear regression
- charts
- dashboard refinement
- PDF reports
- unit tests
- integration tests
- statistical accuracy tests
- security review
- accessibility checks
- bug fixing
- documentation
- final UI refinement

**Week 4 deliverable:**
A tested, documented, presentation-ready system that supports the full required workflow.

### Deadline rule

If the schedule becomes tight, protect the following order:

```text
Core data workflow
→ Descriptive statistics
→ Analysis selection/validation
→ Chi-Square
→ t-tests
→ ANOVA
→ Simple regression
→ Reports/charts polish
→ Optional improvements
```

Do not sacrifice correctness or testing merely to add more features.

---

## 13. Explicitly Out of Scope

Do not build these unless the complete required system is finished and approval is given:

- survey creation
- question builder
- public survey links
- respondent accounts
- response collection
- machine learning
- generative AI
- AI chatbot
- predictive analytics beyond the required simple regression
- advanced forecasting
- multiple linear regression
- real-time collaboration
- billing/subscriptions
- microservices
- native mobile application
- enterprise multi-tenancy

If a request moves outside this scope, flag it before implementing it.

---

## 14. Coding Agent Rules

1. Start by scaffolding the agreed folder structure and verifying the stack.
2. Implement one phase at a time.
3. Keep React, FastAPI, statistical logic, and data-access responsibilities separate.
4. Never put statistical calculations in React.
5. Never let the frontend access PostgreSQL/Supabase directly.
6. Reuse existing services instead of duplicating logic.
7. Validate on the backend even when frontend validation exists.
8. Never hard-code secrets.
9. Add tests with every new core statistical/business function.
10. Preserve working features before making new changes.
11. Document important statistical rules and assumptions.
12. Keep analysis-selection rules modular and easy to extend.
13. Do not add out-of-scope features without approval.
14. When a design detail is unspecified, make a reasonable assumption and continue unless it affects scope, security, architecture, or statistical correctness.

---

## 15. Definition of Done

StatiFy is complete when all three are true:

### Works as software

A researcher can:

```text
Import/Enter Data
→ Classify
→ Validate
→ Analyze
→ Visualize
→ Generate Report
```

### Works as a statistics tool

The system:
- produces accurate results
- checks whether analyses are appropriate
- rejects invalid analyses with clear explanations
- performs the required statistical tests correctly

### Demonstrates the CS contribution

The analysis-selection system is implemented as a testable backend component that:

```text
Classifies variables
→ Determines compatible analyses
→ Checks conditions
→ Selects/rejects analyses
→ Executes the method
→ Validates the result
```

---

## 16. First Task for the Coding Agent

Before implementing features:

1. Create the project structure from Section 3.
2. Set up React, FastAPI, SQLAlchemy, Alembic, and Supabase configuration.
3. Create `.env.example`.
4. Establish the PostgreSQL connection through FastAPI.
5. Set up Supabase Auth token verification.
6. Create the initial database migration.
7. Verify this basic path:

```text
React
  ↓
FastAPI
  ↓
PostgreSQL
  ↓
FastAPI response
  ↓
React
```

8. Only after that works, begin **Week 1**.

Do not start statistical features before the foundation is working.
