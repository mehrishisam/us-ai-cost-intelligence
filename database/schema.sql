CREATE TABLE IF NOT EXISTS research_sources (
    source_id VARCHAR PRIMARY KEY,
    source_type VARCHAR NOT NULL,
    title VARCHAR NOT NULL,
    publisher VARCHAR,
    source_url VARCHAR NOT NULL,
    published_date DATE,
    accessed_date DATE,
    excerpt VARCHAR,
    geographic_scope VARCHAR,
    confidence_score DECIMAL(3, 2)
        CHECK (confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1),
    methodology VARCHAR,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS companies (
    company_id VARCHAR PRIMARY KEY,
    company_name VARCHAR NOT NULL,
    ticker VARCHAR UNIQUE,
    industry VARCHAR NOT NULL,
    subindustry VARCHAR,
    headquarters_country VARCHAR,
    headquarters_city VARCHAR,
    headquarters_state VARCHAR,
    ownership_type VARCHAR,
    company_size_segment VARCHAR,
    annual_revenue_usd DECIMAL(20, 2)
        CHECK (annual_revenue_usd IS NULL OR annual_revenue_usd >= 0),
    revenue_fiscal_year INTEGER,
    employee_count BIGINT
        CHECK (employee_count IS NULL OR employee_count >= 0),
    website VARCHAR,
    research_status VARCHAR NOT NULL DEFAULT 'NOT_STARTED'
        CHECK (research_status IN ('NOT_STARTED', 'IN_PROGRESS', 'REVIEWED', 'COMPLETE')),
    selection_source_name VARCHAR,
    selection_source_url VARCHAR,
    profile_verification_status VARCHAR,
    research_notes VARCHAR,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Canonical workflow catalog. Companies are linked to workflows through
-- ai_adoption_evidence, consumption_assumptions, and ai_consumption_facts.
CREATE TABLE IF NOT EXISTS industry_workflows (
    workflow_id VARCHAR PRIMARY KEY,
    workflow_name VARCHAR NOT NULL UNIQUE,
    definition VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_cost_categories (
    category_id VARCHAR PRIMARY KEY,
    category_name VARCHAR NOT NULL UNIQUE,
    default_unit VARCHAR NOT NULL,
    pricing_basis VARCHAR NOT NULL,
    is_token_based BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS ai_adoption_evidence (
    evidence_id VARCHAR PRIMARY KEY,
    company_id VARCHAR NOT NULL REFERENCES companies(company_id),
    workflow_id VARCHAR REFERENCES industry_workflows(workflow_id),
    source_id VARCHAR NOT NULL REFERENCES research_sources(source_id),
    adoption_status VARCHAR NOT NULL
        CHECK (adoption_status IN (
            'ANNOUNCED', 'PILOT', 'PRODUCTION_VERIFIED', 'DISCONTINUED', 'UNKNOWN'
        )),
    announcement_date DATE,
    evidence_excerpt VARCHAR NOT NULL,
    geographic_scope VARCHAR,
    confidence_score DECIMAL(3, 2)
        CHECK (confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1),
    methodology VARCHAR,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS model_pricing (
    pricing_id VARCHAR PRIMARY KEY,
    provider VARCHAR NOT NULL,
    model_name VARCHAR NOT NULL,
    category_id VARCHAR NOT NULL REFERENCES ai_cost_categories(category_id),
    unit VARCHAR NOT NULL,
    unit_price DECIMAL(20, 8) NOT NULL CHECK (unit_price >= 0),
    currency VARCHAR NOT NULL,
    geography VARCHAR NOT NULL,
    effective_start DATE NOT NULL,
    effective_end DATE,
    source_id VARCHAR REFERENCES research_sources(source_id),
    evidence_type VARCHAR NOT NULL
        CHECK (evidence_type IN ('ACTUAL', 'BENCHMARK', 'ESTIMATED', 'ILLUSTRATIVE')),
    pricing_notes VARCHAR,
    CHECK (effective_end IS NULL OR effective_end >= effective_start)
);

-- One assumption per row keeps assumptions auditable and extensible.
-- scenario_name is intended for values such as LOW, BASE, or HIGH.
CREATE TABLE IF NOT EXISTS consumption_assumptions (
    assumption_id VARCHAR PRIMARY KEY,
    company_id VARCHAR NOT NULL REFERENCES companies(company_id),
    workflow_id VARCHAR REFERENCES industry_workflows(workflow_id),
    scenario_name VARCHAR NOT NULL,
    assumption_name VARCHAR NOT NULL,
    assumption_value DECIMAL(24, 8),
    unit VARCHAR NOT NULL,
    provider VARCHAR,
    model_name VARCHAR,
    source_id VARCHAR REFERENCES research_sources(source_id),
    evidence_type VARCHAR NOT NULL
        CHECK (evidence_type IN ('ACTUAL', 'BENCHMARK', 'ESTIMATED', 'ILLUSTRATIVE')),
    assumption_notes VARCHAR,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (assumption_value IS NULL OR assumption_value >= 0)
);

CREATE TABLE IF NOT EXISTS ai_consumption_facts (
    fact_id VARCHAR PRIMARY KEY,
    company_id VARCHAR NOT NULL REFERENCES companies(company_id),
    workflow_id VARCHAR REFERENCES industry_workflows(workflow_id),
    category_id VARCHAR NOT NULL REFERENCES ai_cost_categories(category_id),
    pricing_id VARCHAR REFERENCES model_pricing(pricing_id),
    assumption_id VARCHAR REFERENCES consumption_assumptions(assumption_id),
    source_id VARCHAR REFERENCES research_sources(source_id),
    provider VARCHAR,
    model_name VARCHAR,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    quantity DECIMAL(24, 8),
    unit VARCHAR NOT NULL,
    cost_amount DECIMAL(20, 8),
    currency VARCHAR,
    evidence_type VARCHAR NOT NULL
        CHECK (evidence_type IN ('ACTUAL', 'BENCHMARK', 'ESTIMATED', 'ILLUSTRATIVE')),
    scenario_name VARCHAR,
    is_cached_input BOOLEAN,
    reasoning_in_output_total BOOLEAN,
    geographic_scope VARCHAR,
    methodology VARCHAR,
    CHECK (period_end >= period_start),
    CHECK (quantity IS NULL OR quantity >= 0),
    CHECK (cost_amount IS NULL OR cost_amount >= 0)
);

CREATE INDEX IF NOT EXISTS idx_companies_industry
    ON companies(industry);

CREATE INDEX IF NOT EXISTS idx_adoption_company
    ON ai_adoption_evidence(company_id);

CREATE INDEX IF NOT EXISTS idx_adoption_workflow
    ON ai_adoption_evidence(workflow_id);

CREATE INDEX IF NOT EXISTS idx_pricing_model_dates
    ON model_pricing(provider, model_name, effective_start, effective_end);

CREATE INDEX IF NOT EXISTS idx_consumption_company_period
    ON ai_consumption_facts(company_id, period_start, period_end);

CREATE INDEX IF NOT EXISTS idx_consumption_evidence_type
    ON ai_consumption_facts(evidence_type);