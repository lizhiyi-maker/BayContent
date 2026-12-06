CREATE TABLE products (
    tenant_id text NOT NULL, product_id text NOT NULL, name text NOT NULL, category text NOT NULL,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, product_id)
);
CREATE TABLE sources (
    tenant_id text NOT NULL, source_id text NOT NULL, product_id text NOT NULL, filename text NOT NULL,
    media_type text NOT NULL, body bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, source_id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE TABLE product_facts (
    tenant_id text NOT NULL, product_id text NOT NULL, fact_id text NOT NULL, version integer NOT NULL,
    data jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, product_id, version, fact_id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE TABLE rules (
    tenant_id text NOT NULL, rule_id text NOT NULL, version integer NOT NULL, data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, rule_id, version)
);
CREATE TABLE insights (
    tenant_id text NOT NULL, insight_id text NOT NULL, data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, insight_id)
);
CREATE TABLE jobs (
    tenant_id text NOT NULL, job_id text NOT NULL, product_id text NOT NULL, product_version integer NOT NULL,
    kind text NOT NULL CHECK (kind IN ('content','image')),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN (
        'queued','running','needs_input','needs_review','approved','exported','failed','cancelled'
    )),
    targets jsonb NOT NULL, payload jsonb NOT NULL, facts jsonb NOT NULL,
    idempotency_key text NOT NULL, claim_id text,
    created_at timestamptz NOT NULL DEFAULT now(), heartbeat_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, job_id), UNIQUE (tenant_id, idempotency_key),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE INDEX jobs_queued ON jobs (created_at, job_id) WHERE status = 'queued';
CREATE INDEX jobs_running ON jobs (heartbeat_at) WHERE status = 'running';
CREATE INDEX jobs_product ON jobs (tenant_id, product_id, created_at DESC);
CREATE TABLE job_nodes (
    tenant_id text NOT NULL, job_id text NOT NULL, target text NOT NULL, name text NOT NULL,
    position integer NOT NULL, status text NOT NULL DEFAULT 'pending', attempts integer NOT NULL DEFAULT 0,
    result jsonb, error jsonb,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, job_id, target, name),
    FOREIGN KEY (tenant_id, job_id) REFERENCES jobs
);
CREATE TABLE artifacts (
    tenant_id text NOT NULL, artifact_id text NOT NULL, version integer NOT NULL,
    product_id text NOT NULL, job_id text NOT NULL, status text NOT NULL,
    data jsonb NOT NULL, brief jsonb NOT NULL, rule_versions jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, artifact_id, version),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products,
    FOREIGN KEY (tenant_id, job_id) REFERENCES jobs
);
CREATE INDEX artifacts_product ON artifacts (tenant_id, product_id);
CREATE INDEX artifacts_job ON artifacts (tenant_id, job_id);
CREATE TABLE checks (
    tenant_id text NOT NULL, artifact_id text NOT NULL, version integer NOT NULL, check_id text NOT NULL,
    data jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, artifact_id, version, check_id),
    FOREIGN KEY (tenant_id, artifact_id, version) REFERENCES artifacts
);
CREATE TABLE approvals (
    tenant_id text NOT NULL, approval_id text NOT NULL, product_id text NOT NULL,
    target_type text NOT NULL CHECK (target_type IN ('artifact','image')),
    target_id text NOT NULL, version integer NOT NULL, approved_by text NOT NULL,
    rule_versions jsonb NOT NULL, revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, approval_id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE UNIQUE INDEX approvals_active ON approvals (tenant_id, target_type, target_id, version)
    WHERE revoked_at IS NULL;
CREATE TABLE product_images (
    tenant_id text NOT NULL, source_image_id text NOT NULL, product_id text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, source_image_id),
    FOREIGN KEY (tenant_id, source_image_id) REFERENCES sources,
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE TABLE image_candidates (
    tenant_id text NOT NULL, image_id text NOT NULL, product_id text NOT NULL, job_id text NOT NULL,
    status text NOT NULL, data jsonb NOT NULL, body bytea NOT NULL, rule_versions jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, image_id),
    FOREIGN KEY (tenant_id, job_id) REFERENCES jobs,
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);
CREATE INDEX image_candidates_product ON image_candidates (tenant_id, product_id);
