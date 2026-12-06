CREATE TABLE public.dinosaur (
    id integer NOT NULL,
    dinosaur_type_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    version character varying(64) DEFAULT 'Original'::character varying NOT NULL
);

CREATE TABLE public.dinosaur_type (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    wikipedia_page_id integer NOT NULL,
    wikipedia_title character varying(255) NOT NULL,
    insert_date timestamp without time zone NOT NULL,
    main_image_url character varying(2048),
    fossils_insert_time timestamp with time zone,
    wikipedia_revision_id integer,
    article_date timestamp with time zone,
    content_hash character varying(64),
    birth double precision,
    death double precision,
    period character varying(255),
    cladogram json DEFAULT '{}'::json NOT NULL,
    diet_type character varying(64),
    long_description text,
    article text,
    length character varying(128),
    mass character varying(128),
    location character varying(512),
    short_description text,
    llm_enriched boolean DEFAULT false NOT NULL,
    llm_enriched_at timestamp with time zone,
    taxon_group character varying(64) DEFAULT 'dinosaur'::character varying NOT NULL,
    source_category character varying(255)
);

CREATE SEQUENCE public.dinosaur_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.dinosaur_id_seq OWNED BY public.dinosaur_type.id;

CREATE SEQUENCE public.dinosaur_id_seq1
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.dinosaur_id_seq1 OWNED BY public.dinosaur.id;

CREATE TABLE public.dinosaur_knowledge_chunk (
    id integer NOT NULL,
    source_id integer NOT NULL,
    document_id character varying(512) NOT NULL,
    chunk_id character varying(512) NOT NULL,
    chunk_index integer NOT NULL,
    start_index integer NOT NULL,
    text text NOT NULL,
    embedding_text text NOT NULL,
    embedding json NOT NULL,
    embedding_hash character varying(64) NOT NULL,
    document_hash character varying(64) NOT NULL,
    pipeline_fingerprint character varying(64) NOT NULL,
    metadata_json json NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE public.dinosaur_knowledge_chunk_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.dinosaur_knowledge_chunk_id_seq OWNED BY public.dinosaur_knowledge_chunk.id;

CREATE TABLE public.dinosaur_knowledge_doc (
    id integer NOT NULL,
    source_id integer NOT NULL,
    document_id character varying(512) NOT NULL,
    text text NOT NULL,
    doc_source character varying(32) NOT NULL,
    provenance_source_id character varying(255) NOT NULL,
    title character varying(1024) NOT NULL,
    section character varying(1024),
    section_path json NOT NULL,
    section_depth integer,
    section_ordinal integer,
    source_url character varying(2048),
    published_at timestamp with time zone,
    updated_at_source timestamp with time zone,
    namespace character varying(64),
    subject_id character varying(64),
    extra_metadata json NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE public.dinosaur_knowledge_doc_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.dinosaur_knowledge_doc_id_seq OWNED BY public.dinosaur_knowledge_doc.id;

CREATE TABLE public.dinosaur_knowledge_source (
    id integer NOT NULL,
    subject_kind character varying(32) NOT NULL,
    subject_id character varying(64) NOT NULL,
    subject_name character varying(255) NOT NULL,
    source character varying(32) NOT NULL,
    source_version character varying(255),
    source_hash character varying(64),
    content_hash character varying(64),
    embedded_hash character varying(64),
    embedded_pipeline_fingerprint character varying(64),
    indexed_hash character varying(64),
    indexed_pipeline_fingerprint character varying(64),
    acquisition_status character varying(16) NOT NULL,
    embed_status character varying(16) NOT NULL,
    index_status character varying(16) NOT NULL,
    acquisition_attempts integer NOT NULL,
    embed_attempts integer NOT NULL,
    index_attempts integer NOT NULL,
    acquisition_error text,
    embed_error text,
    index_error text,
    acquisition_started_at timestamp with time zone,
    acquisition_finished_at timestamp with time zone,
    embed_started_at timestamp with time zone,
    embed_finished_at timestamp with time zone,
    index_started_at timestamp with time zone,
    index_finished_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE public.dinosaur_knowledge_source_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.dinosaur_knowledge_source_id_seq OWNED BY public.dinosaur_knowledge_source.id;

CREATE SEQUENCE public.field_fossil_id_seq
    START WITH 1000000000
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

CREATE SEQUENCE public.field_job_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

CREATE SEQUENCE public.field_site_id_seq
    START WITH 1000000000
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

CREATE TABLE public.fossil (
    id integer NOT NULL,
    dinosaur_id integer NOT NULL,
    identified_name character varying(255),
    latitude numeric(9,6),
    longitude numeric(9,6),
    country_code character varying(2),
    state character varying(100),
    geological_formation character varying(255),
    min_age_ma numeric(5,2),
    max_age_ma numeric(5,2),
    description text,
    early_interval character varying(100),
    family character varying(100),
    collection_name character varying(255),
    collection_dates character varying(100),
    stratcomments text,
    lithdescript character varying(500),
    collectors character varying(500),
    museum character varying(100),
    pres_mode character varying(100),
    preservation_quality character varying(50),
    abund_value integer,
    abund_unit character varying(50),
    main_image_url character varying(2048),
    collection_type character varying(50),
    occurrence_comments text,
    composition character varying(100),
    architecture character varying(100),
    fragmentation character varying(100),
    identified_rank character varying(50),
    accepted_name character varying(255),
    accepted_no integer,
    accepted_rank character varying(50),
    accepted_attr character varying(255),
    genus character varying(100),
    taxon_order character varying(100),
    taxon_class character varying(100),
    phylum character varying(100),
    geogcomments text,
    geogscale character varying(100),
    geoplate integer,
    latlng_basis character varying(100),
    latlng_precision integer,
    paleolat numeric(9,6),
    paleolng numeric(9,6),
    paleomodel character varying(50),
    paleoage character varying(50),
    stratscale character varying(100),
    lithology1 character varying(100),
    lithadj1 character varying(100),
    concentration character varying(100),
    temporal_resolution character varying(100),
    collection_aka character varying(255),
    collection_no integer,
    collection_methods text,
    research_group character varying(100),
    fossilsfrom1 character varying(10),
    size_classes character varying(100),
    record_type character varying(20),
    diet character varying(100),
    environment character varying(255),
    taxon_environment character varying(100),
    life_habit character varying(255),
    motility character varying(100),
    reproduction character varying(255),
    ontogeny character varying(255),
    reference_no integer,
    ref_author character varying(255),
    ref_pubyr integer,
    reid_no integer,
    articulated_parts character varying(100),
    associated_parts character varying(255),
    common_body_parts character varying(255),
    rare_body_parts character varying(255),
    feed_pred_traces character varying(255),
    artifacts character varying(255),
    component_comments text,
    identified_no integer,
    taxon_difference character varying(100),
    county character varying(100),
    altitude_value numeric(9,2),
    altitude_unit character varying(50),
    protected character varying(20),
    geological_group character varying(255),
    geological_member character varying(255),
    strat_zone character varying(100),
    localsection character varying(255),
    localbed character varying(255),
    localbedunit character varying(100),
    localorder character varying(50),
    regionalsection character varying(255),
    regionalbed character varying(255),
    regionalbedunit character varying(100),
    regionalorder character varying(50),
    late_interval character varying(100),
    lithification1 character varying(100),
    minor_lithology1 character varying(100),
    lithology2 character varying(100),
    lithadj2 character varying(100),
    lithification2 character varying(100),
    minor_lithology2 character varying(100),
    fossilsfrom2 character varying(10),
    collection_coverage character varying(100),
    collection_size character varying(100),
    rock_censused character varying(255),
    collection_comments text,
    taxonomy_comments text,
    thickness character varying(100),
    reinforcement character varying(100),
    plant_organ character varying(100),
    preservation_comments text,
    spatial_resolution character varying(100),
    lagerstatten character varying(100),
    orientation character varying(100),
    abund_in_sediment character varying(100),
    sorting character varying(100),
    bioerosion character varying(100),
    encrustation character varying(100),
    tectonic_setting character varying(100),
    geology_comments text,
    site_id integer,
    llm_rock_type character varying(64),
    llm_category character varying(32),
    llm_subcategory character varying(64),
    llm_preservation_quality character varying(32),
    llm_completeness character varying(32),
    llm_enriched boolean DEFAULT false NOT NULL,
    llm_description text,
    llm_imp_rock_type character varying(64),
    llm_imp_category character varying(32),
    llm_imp_subcategory character varying(64),
    llm_imp_preservation_quality character varying(32),
    llm_imp_completeness character varying(32),
    data_source character varying(16) DEFAULT 'archive'::character varying NOT NULL,
    depth_cm integer,
    version character varying(64) DEFAULT 'Original'::character varying NOT NULL
);

CREATE SEQUENCE public.fossil_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.fossil_id_seq OWNED BY public.fossil.id;

CREATE TABLE public.game_config_release (
    id integer NOT NULL,
    active_version integer NOT NULL,
    active_checksum character varying(64) NOT NULL,
    revision_id integer NOT NULL,
    activated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    activated_by_user_id integer,
    CONSTRAINT ck_game_config_release_singleton CHECK ((id = 1))
);

CREATE SEQUENCE public.game_config_release_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.game_config_release_id_seq OWNED BY public.game_config_release.id;

CREATE TABLE public.game_config_revision (
    id integer NOT NULL,
    version integer NOT NULL,
    documents json NOT NULL,
    checksum character varying(64) NOT NULL,
    source character varying(16) DEFAULT 'admin'::character varying NOT NULL,
    note text DEFAULT ''::text NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by_user_id integer
);

CREATE SEQUENCE public.game_config_revision_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.game_config_revision_id_seq OWNED BY public.game_config_revision.id;

CREATE TABLE public.lfd_job_runs (
    id character varying(36) NOT NULL,
    job_id character varying(100) NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    exit_code integer,
    duration_s double precision,
    summary text
);

CREATE TABLE public.lfd_jobs (
    id character varying(64) NOT NULL,
    queue character varying(50) DEFAULT 'default'::character varying NOT NULL,
    kind character varying(100) NOT NULL,
    subject character varying(200),
    owner character varying(100),
    payload json NOT NULL,
    progress json,
    result json,
    status character varying(20) NOT NULL,
    error_code character varying(64),
    error text,
    priority integer DEFAULT 0 NOT NULL,
    dedupe_key character varying(200),
    attempts integer DEFAULT 0 NOT NULL,
    max_attempts integer DEFAULT 1 NOT NULL,
    cancel_requested boolean DEFAULT false NOT NULL,
    run_after timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    started_at timestamp with time zone,
    finished_at timestamp with time zone,
    locked_until timestamp with time zone,
    lease_token character varying(36),
    worker character varying(200)
);

CREATE TABLE public.lfd_llm_usage (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    feature character varying(64) NOT NULL,
    model character varying(64) NOT NULL,
    user_id character varying(64),
    input_tokens integer NOT NULL,
    cached_tokens integer NOT NULL,
    output_tokens integer NOT NULL,
    images integer NOT NULL,
    audio_seconds double precision NOT NULL,
    cost_usd double precision NOT NULL
);

CREATE SEQUENCE public.lfd_llm_usage_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.lfd_llm_usage_id_seq OWNED BY public.lfd_llm_usage.id;

CREATE TABLE public.site (
    site_id integer NOT NULL,
    latitude numeric(9,6),
    longitude numeric(9,6),
    country_code character varying(2),
    state character varying(100),
    rock_type character varying(100),
    formation character varying(255),
    min_age_ma numeric(5,2),
    max_age_ma numeric(5,2),
    site_type_id integer,
    data_source character varying(16) DEFAULT 'archive'::character varying NOT NULL,
    period character varying(20),
    odd_dino_count double precision,
    odd_fossil_count double precision,
    odd_completeness double precision,
    odd_quality double precision,
    odd_depth double precision,
    how_discovered character varying(32),
    created_at timestamp with time zone,
    version character varying(64) DEFAULT 'Original'::character varying NOT NULL,
    survey_fossil_count integer
);

CREATE SEQUENCE public.site_clean_site_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.site_clean_site_id_seq OWNED BY public.site.site_id;

CREATE TABLE public.site_type (
    id integer NOT NULL,
    period character varying(20) NOT NULL,
    rock_type character varying(100) NOT NULL,
    main_image_url character varying(512)
);

CREATE SEQUENCE public.site_type_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.site_type_id_seq OWNED BY public.site_type.id;

CREATE TABLE public.tool (
    id integer NOT NULL,
    tool_type_id integer NOT NULL,
    spawn_date timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    level integer DEFAULT 1 NOT NULL,
    params_json json NOT NULL,
    version character varying(64) DEFAULT 'Original'::character varying NOT NULL
);

CREATE TABLE public.tool_type (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    category character varying(50) NOT NULL,
    scientific_tool character varying(100) NOT NULL,
    description character varying(500) NOT NULL,
    rarity integer NOT NULL,
    main_image_url character varying(512),
    action character varying(40) DEFAULT 'Use'::character varying NOT NULL,
    default_params_json json NOT NULL
);

CREATE SEQUENCE public.tool_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.tool_id_seq OWNED BY public.tool_type.id;

CREATE SEQUENCE public.tool_id_seq1
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.tool_id_seq1 OWNED BY public.tool.id;

CREATE TABLE public.tool_session (
    id integer NOT NULL,
    user_id integer NOT NULL,
    tool_id integer NOT NULL,
    action_key character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    started_at timestamp without time zone NOT NULL,
    expires_at timestamp without time zone,
    ended_at timestamp without time zone,
    used_duration_s integer,
    stop_reason character varying(16),
    params_json jsonb NOT NULL,
    state_json jsonb NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);

CREATE TABLE public.tool_session_event (
    id integer NOT NULL,
    session_id integer NOT NULL,
    event_type character varying(32) NOT NULL,
    site_id integer,
    due_at timestamp without time zone NOT NULL,
    status character varying(16) NOT NULL,
    lat double precision,
    lon double precision,
    payload_json jsonb NOT NULL,
    created_at timestamp without time zone NOT NULL,
    processed_at timestamp without time zone
);

CREATE SEQUENCE public.tool_session_event_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.tool_session_event_id_seq OWNED BY public.tool_session_event.id;

CREATE SEQUENCE public.tool_session_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.tool_session_id_seq OWNED BY public.tool_session.id;

CREATE TABLE public."user" (
    id integer NOT NULL,
    username character varying(50) NOT NULL,
    email character varying(255) NOT NULL,
    firebase_uid character varying,
    created_at timestamp without time zone NOT NULL,
    full_name character varying(200),
    image_url character varying(2048),
    display_name character varying(200) NOT NULL,
    specialization character varying(200) NOT NULL,
    years_of_experience integer NOT NULL,
    notable_discovery character varying(500) NOT NULL,
    favorite_era character varying(200) NOT NULL,
    xp integer NOT NULL,
    level integer NOT NULL,
    achievements json NOT NULL,
    bio character varying(2000) NOT NULL,
    current_location character varying(200) NOT NULL,
    is_admin boolean NOT NULL,
    total_distance_m double precision DEFAULT '0'::double precision NOT NULL,
    weekly_distance_m double precision DEFAULT '0'::double precision NOT NULL,
    distance_week_start date,
    distance_synced_at timestamp without time zone,
    active_distance_m double precision DEFAULT '0'::double precision NOT NULL,
    active_weekly_distance_m double precision DEFAULT '0'::double precision NOT NULL,
    skill_xp jsonb NOT NULL,
    skill_breakdown jsonb NOT NULL
);

CREATE TABLE public.user_device_token (
    id integer NOT NULL,
    user_id integer NOT NULL,
    token character varying(512) NOT NULL,
    platform character varying(16) NOT NULL,
    created_at timestamp without time zone NOT NULL,
    last_used_at timestamp without time zone
);

CREATE SEQUENCE public.user_device_token_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_device_token_id_seq OWNED BY public.user_device_token.id;

CREATE TABLE public.user_dinosaur (
    id integer NOT NULL,
    user_id integer NOT NULL,
    dinosaur_id integer NOT NULL,
    role character varying(16) NOT NULL,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE public.user_dinosaur_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_dinosaur_id_seq OWNED BY public.user_dinosaur.id;

CREATE TABLE public.user_fossil (
    id integer NOT NULL,
    user_id integer NOT NULL,
    fossil_id integer NOT NULL,
    role character varying(16) NOT NULL,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE public.user_fossil_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_fossil_id_seq OWNED BY public.user_fossil.id;

CREATE SEQUENCE public.user_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_id_seq OWNED BY public."user".id;

CREATE TABLE public.user_notification (
    id integer NOT NULL,
    user_id integer NOT NULL,
    type character varying NOT NULL,
    actor_user_id integer,
    read boolean DEFAULT false NOT NULL,
    created_at timestamp without time zone NOT NULL,
    site_id integer
);

CREATE SEQUENCE public.user_notification_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_notification_id_seq OWNED BY public.user_notification.id;

CREATE TABLE public.user_site (
    id integer NOT NULL,
    user_id integer NOT NULL,
    site_id integer NOT NULL,
    role character varying(16) NOT NULL,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    source_session_id integer,
    documented boolean DEFAULT false NOT NULL,
    was_first boolean DEFAULT false NOT NULL,
    identify_period_wrongs integer DEFAULT 0 NOT NULL,
    identify_rock_wrongs integer DEFAULT 0 NOT NULL,
    period_identified boolean DEFAULT false NOT NULL,
    rock_identified boolean DEFAULT false NOT NULL,
    locate_in_situ_awarded boolean DEFAULT false NOT NULL,
    documentation_progress double precision DEFAULT '0'::double precision NOT NULL
);

CREATE SEQUENCE public.user_site_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_site_id_seq OWNED BY public.user_site.id;

CREATE TABLE public.user_tool (
    user_id integer NOT NULL,
    tool_id integer NOT NULL,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    action character varying(32) DEFAULT 'owned'::character varying NOT NULL
);

CREATE TABLE public.user_user (
    id integer NOT NULL,
    user_id1 integer NOT NULL,
    user_id2 integer NOT NULL,
    relationship_type character varying(32) NOT NULL,
    action_user_id integer NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);

CREATE SEQUENCE public.user_user_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.user_user_id_seq OWNED BY public.user_user.id;

CREATE TABLE public.weather (
    id integer NOT NULL,
    cell_i integer NOT NULL,
    cell_j integer NOT NULL,
    center_lat double precision NOT NULL,
    center_lon double precision NOT NULL,
    valid_at timestamp with time zone NOT NULL,
    is_forecast boolean NOT NULL,
    weather_type character varying(32) NOT NULL,
    temperature_c double precision NOT NULL,
    wmo_code integer NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);

CREATE SEQUENCE public.weather_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.weather_id_seq OWNED BY public.weather.id;

ALTER TABLE ONLY public.dinosaur ALTER COLUMN id SET DEFAULT nextval('public.dinosaur_id_seq1'::regclass);

ALTER TABLE ONLY public.dinosaur_knowledge_chunk ALTER COLUMN id SET DEFAULT nextval('public.dinosaur_knowledge_chunk_id_seq'::regclass);

ALTER TABLE ONLY public.dinosaur_knowledge_doc ALTER COLUMN id SET DEFAULT nextval('public.dinosaur_knowledge_doc_id_seq'::regclass);

ALTER TABLE ONLY public.dinosaur_knowledge_source ALTER COLUMN id SET DEFAULT nextval('public.dinosaur_knowledge_source_id_seq'::regclass);

ALTER TABLE ONLY public.dinosaur_type ALTER COLUMN id SET DEFAULT nextval('public.dinosaur_id_seq'::regclass);

ALTER TABLE ONLY public.fossil ALTER COLUMN id SET DEFAULT nextval('public.fossil_id_seq'::regclass);

ALTER TABLE ONLY public.game_config_release ALTER COLUMN id SET DEFAULT nextval('public.game_config_release_id_seq'::regclass);

ALTER TABLE ONLY public.game_config_revision ALTER COLUMN id SET DEFAULT nextval('public.game_config_revision_id_seq'::regclass);

ALTER TABLE ONLY public.lfd_llm_usage ALTER COLUMN id SET DEFAULT nextval('public.lfd_llm_usage_id_seq'::regclass);

ALTER TABLE ONLY public.site ALTER COLUMN site_id SET DEFAULT nextval('public.site_clean_site_id_seq'::regclass);

ALTER TABLE ONLY public.site_type ALTER COLUMN id SET DEFAULT nextval('public.site_type_id_seq'::regclass);

ALTER TABLE ONLY public.tool ALTER COLUMN id SET DEFAULT nextval('public.tool_id_seq1'::regclass);

ALTER TABLE ONLY public.tool_session ALTER COLUMN id SET DEFAULT nextval('public.tool_session_id_seq'::regclass);

ALTER TABLE ONLY public.tool_session_event ALTER COLUMN id SET DEFAULT nextval('public.tool_session_event_id_seq'::regclass);

ALTER TABLE ONLY public.tool_type ALTER COLUMN id SET DEFAULT nextval('public.tool_id_seq'::regclass);

ALTER TABLE ONLY public."user" ALTER COLUMN id SET DEFAULT nextval('public.user_id_seq'::regclass);

ALTER TABLE ONLY public.user_device_token ALTER COLUMN id SET DEFAULT nextval('public.user_device_token_id_seq'::regclass);

ALTER TABLE ONLY public.user_dinosaur ALTER COLUMN id SET DEFAULT nextval('public.user_dinosaur_id_seq'::regclass);

ALTER TABLE ONLY public.user_fossil ALTER COLUMN id SET DEFAULT nextval('public.user_fossil_id_seq'::regclass);

ALTER TABLE ONLY public.user_notification ALTER COLUMN id SET DEFAULT nextval('public.user_notification_id_seq'::regclass);

ALTER TABLE ONLY public.user_site ALTER COLUMN id SET DEFAULT nextval('public.user_site_id_seq'::regclass);

ALTER TABLE ONLY public.user_user ALTER COLUMN id SET DEFAULT nextval('public.user_user_id_seq'::regclass);

ALTER TABLE ONLY public.weather ALTER COLUMN id SET DEFAULT nextval('public.weather_id_seq'::regclass);

ALTER TABLE ONLY public.dinosaur_knowledge_chunk
    ADD CONSTRAINT dinosaur_knowledge_chunk_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dinosaur_knowledge_doc
    ADD CONSTRAINT dinosaur_knowledge_doc_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dinosaur_knowledge_source
    ADD CONSTRAINT dinosaur_knowledge_source_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dinosaur_type
    ADD CONSTRAINT dinosaur_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dinosaur
    ADD CONSTRAINT dinosaur_pkey1 PRIMARY KEY (id);

ALTER TABLE ONLY public.fossil
    ADD CONSTRAINT fossil_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.game_config_release
    ADD CONSTRAINT game_config_release_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.game_config_revision
    ADD CONSTRAINT game_config_revision_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_job_runs
    ADD CONSTRAINT lfd_job_runs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_jobs
    ADD CONSTRAINT lfd_jobs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_llm_usage
    ADD CONSTRAINT lfd_llm_usage_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_tool
    ADD CONSTRAINT pk_user_tool PRIMARY KEY (user_id, tool_id, "timestamp");

ALTER TABLE ONLY public.site
    ADD CONSTRAINT site_clean_pkey PRIMARY KEY (site_id);

ALTER TABLE ONLY public.site_type
    ADD CONSTRAINT site_type_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.tool_type
    ADD CONSTRAINT tool_name_key UNIQUE (name);

ALTER TABLE ONLY public.tool_type
    ADD CONSTRAINT tool_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.tool
    ADD CONSTRAINT tool_pkey1 PRIMARY KEY (id);

ALTER TABLE ONLY public.tool_session_event
    ADD CONSTRAINT tool_session_event_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.tool_session
    ADD CONSTRAINT tool_session_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dinosaur_knowledge_chunk
    ADD CONSTRAINT uq_dinosaur_knowledge_chunk_source_chunk UNIQUE (source_id, chunk_id);

ALTER TABLE ONLY public.dinosaur_knowledge_doc
    ADD CONSTRAINT uq_dinosaur_knowledge_doc_source_document UNIQUE (source_id, document_id);

ALTER TABLE ONLY public.dinosaur_knowledge_source
    ADD CONSTRAINT uq_dinosaur_knowledge_source_subject_source UNIQUE (subject_kind, subject_id, source);

ALTER TABLE ONLY public.site_type
    ADD CONSTRAINT uq_site_type_period_rock_type UNIQUE (period, rock_type);

ALTER TABLE ONLY public.user_dinosaur
    ADD CONSTRAINT uq_user_dinosaur_user_dinosaur_role UNIQUE (user_id, dinosaur_id, role);

ALTER TABLE ONLY public.user_fossil
    ADD CONSTRAINT uq_user_fossil_user_fossil_role UNIQUE (user_id, fossil_id, role);

ALTER TABLE ONLY public.user_site
    ADD CONSTRAINT uq_user_site_user_site_role UNIQUE (user_id, site_id, role);

ALTER TABLE ONLY public.weather
    ADD CONSTRAINT uq_weather_cell_valid_at UNIQUE (cell_i, cell_j, valid_at);

ALTER TABLE ONLY public.user_device_token
    ADD CONSTRAINT user_device_token_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_device_token
    ADD CONSTRAINT user_device_token_token_key UNIQUE (token);

ALTER TABLE ONLY public.user_dinosaur
    ADD CONSTRAINT user_dinosaur_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_fossil
    ADD CONSTRAINT user_fossil_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_notification
    ADD CONSTRAINT user_notification_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_site
    ADD CONSTRAINT user_site_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_user
    ADD CONSTRAINT user_user_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.weather
    ADD CONSTRAINT weather_pkey PRIMARY KEY (id);

CREATE INDEX ix_dinosaur_created_at ON public.dinosaur USING btree (created_at);

CREATE INDEX ix_dinosaur_dinosaur_type_id ON public.dinosaur USING btree (dinosaur_type_id);

CREATE INDEX ix_dinosaur_knowledge_chunk_chunk_id ON public.dinosaur_knowledge_chunk USING btree (chunk_id);

CREATE INDEX ix_dinosaur_knowledge_chunk_document_id ON public.dinosaur_knowledge_chunk USING btree (document_id);

CREATE INDEX ix_dinosaur_knowledge_chunk_embedding_hash ON public.dinosaur_knowledge_chunk USING btree (embedding_hash);

CREATE INDEX ix_dinosaur_knowledge_chunk_pipeline_fingerprint ON public.dinosaur_knowledge_chunk USING btree (pipeline_fingerprint);

CREATE INDEX ix_dinosaur_knowledge_chunk_source_id ON public.dinosaur_knowledge_chunk USING btree (source_id);

CREATE INDEX ix_dinosaur_knowledge_doc_doc_source ON public.dinosaur_knowledge_doc USING btree (doc_source);

CREATE INDEX ix_dinosaur_knowledge_doc_document_id ON public.dinosaur_knowledge_doc USING btree (document_id);

CREATE INDEX ix_dinosaur_knowledge_doc_provenance_source_id ON public.dinosaur_knowledge_doc USING btree (provenance_source_id);

CREATE INDEX ix_dinosaur_knowledge_doc_source_id ON public.dinosaur_knowledge_doc USING btree (source_id);

CREATE INDEX ix_dinosaur_knowledge_source_acquisition_status ON public.dinosaur_knowledge_source USING btree (acquisition_status);

CREATE INDEX ix_dinosaur_knowledge_source_content_hash ON public.dinosaur_knowledge_source USING btree (content_hash);

CREATE INDEX ix_dinosaur_knowledge_source_embed_status ON public.dinosaur_knowledge_source USING btree (embed_status);

CREATE INDEX ix_dinosaur_knowledge_source_index_status ON public.dinosaur_knowledge_source USING btree (index_status);

CREATE INDEX ix_dinosaur_knowledge_source_source ON public.dinosaur_knowledge_source USING btree (source);

CREATE INDEX ix_dinosaur_knowledge_source_subject_id ON public.dinosaur_knowledge_source USING btree (subject_id);

CREATE INDEX ix_dinosaur_knowledge_source_subject_kind ON public.dinosaur_knowledge_source USING btree (subject_kind);

CREATE INDEX ix_dinosaur_knowledge_source_subject_name ON public.dinosaur_knowledge_source USING btree (subject_name);

CREATE INDEX ix_dinosaur_type_content_hash ON public.dinosaur_type USING btree (content_hash);

CREATE INDEX ix_dinosaur_type_llm_enriched ON public.dinosaur_type USING btree (llm_enriched);

CREATE INDEX ix_dinosaur_type_name ON public.dinosaur_type USING btree (name);

CREATE INDEX ix_dinosaur_type_taxon_group ON public.dinosaur_type USING btree (taxon_group);

CREATE UNIQUE INDEX ix_dinosaur_type_wikipedia_page_id ON public.dinosaur_type USING btree (wikipedia_page_id);

CREATE INDEX ix_dinosaur_type_wikipedia_revision_id ON public.dinosaur_type USING btree (wikipedia_revision_id);

CREATE UNIQUE INDEX ix_dinosaur_wikipedia_title ON public.dinosaur_type USING btree (wikipedia_title);

CREATE INDEX ix_fossil_data_source ON public.fossil USING btree (data_source);

CREATE INDEX ix_fossil_dinosaur_id ON public.fossil USING btree (dinosaur_id);

CREATE INDEX ix_fossil_llm_enriched ON public.fossil USING btree (llm_enriched);

CREATE INDEX ix_fossil_site_id ON public.fossil USING btree (site_id);

CREATE INDEX ix_game_config_revision_checksum ON public.game_config_revision USING btree (checksum);

CREATE INDEX ix_game_config_revision_created_at ON public.game_config_revision USING btree (created_at);

CREATE UNIQUE INDEX ix_game_config_revision_version ON public.game_config_revision USING btree (version);

CREATE INDEX ix_lfd_job_runs_job_started ON public.lfd_job_runs USING btree (job_id, started_at);

CREATE INDEX ix_lfd_jobs_claim ON public.lfd_jobs USING btree (queue, status, priority, run_after);

CREATE INDEX ix_lfd_jobs_finished ON public.lfd_jobs USING btree (status, finished_at);

CREATE INDEX ix_lfd_jobs_owner ON public.lfd_jobs USING btree (owner, created_at);

CREATE INDEX ix_lfd_jobs_subject ON public.lfd_jobs USING btree (subject, created_at);

CREATE INDEX ix_lfd_llm_usage_created_at ON public.lfd_llm_usage USING btree (created_at);

CREATE INDEX ix_lfd_llm_usage_user_created ON public.lfd_llm_usage USING btree (user_id, created_at);

CREATE INDEX ix_site_created_at ON public.site USING btree (created_at);

CREATE INDEX ix_site_data_source ON public.site USING btree (data_source);

CREATE INDEX ix_site_data_source_latitude_longitude ON public.site USING btree (data_source, latitude, longitude);

CREATE INDEX ix_site_site_type_id ON public.site USING btree (site_type_id);

CREATE INDEX ix_tool_session_action_key ON public.tool_session USING btree (action_key);

CREATE INDEX ix_tool_session_event_due_at ON public.tool_session_event USING btree (due_at);

CREATE INDEX ix_tool_session_event_session_id ON public.tool_session_event USING btree (session_id);

CREATE INDEX ix_tool_session_event_status ON public.tool_session_event USING btree (status);

CREATE INDEX ix_tool_session_expires_at ON public.tool_session USING btree (expires_at);

CREATE INDEX ix_tool_session_status ON public.tool_session USING btree (status);

CREATE INDEX ix_tool_session_tool_id ON public.tool_session USING btree (tool_id);

CREATE INDEX ix_tool_session_user_id ON public.tool_session USING btree (user_id);

CREATE INDEX ix_tool_spawn_date ON public.tool USING btree (spawn_date);

CREATE INDEX ix_tool_tool_type_id ON public.tool USING btree (tool_type_id);

CREATE UNIQUE INDEX ix_tool_type_name ON public.tool_type USING btree (name);

CREATE INDEX ix_user_device_token_token ON public.user_device_token USING btree (token);

CREATE INDEX ix_user_device_token_user_id ON public.user_device_token USING btree (user_id);

CREATE INDEX ix_user_dinosaur_dinosaur_id ON public.user_dinosaur USING btree (dinosaur_id);

CREATE INDEX ix_user_dinosaur_dinosaur_id_timestamp ON public.user_dinosaur USING btree (dinosaur_id, "timestamp");

CREATE INDEX ix_user_dinosaur_timestamp ON public.user_dinosaur USING btree ("timestamp");

CREATE INDEX ix_user_dinosaur_user_id ON public.user_dinosaur USING btree (user_id);

CREATE UNIQUE INDEX ix_user_email ON public."user" USING btree (email);

CREATE UNIQUE INDEX ix_user_firebase_uid ON public."user" USING btree (firebase_uid);

CREATE INDEX ix_user_fossil_fossil_id ON public.user_fossil USING btree (fossil_id);

CREATE INDEX ix_user_fossil_fossil_id_timestamp ON public.user_fossil USING btree (fossil_id, "timestamp");

CREATE INDEX ix_user_fossil_timestamp ON public.user_fossil USING btree ("timestamp");

CREATE INDEX ix_user_fossil_user_id ON public.user_fossil USING btree (user_id);

CREATE INDEX ix_user_notification_site_id ON public.user_notification USING btree (site_id);

CREATE INDEX ix_user_notification_user_id ON public.user_notification USING btree (user_id);

CREATE INDEX ix_user_site_site_id ON public.user_site USING btree (site_id);

CREATE INDEX ix_user_site_site_id_timestamp ON public.user_site USING btree (site_id, "timestamp");

CREATE INDEX ix_user_site_source_session_id ON public.user_site USING btree (source_session_id);

CREATE INDEX ix_user_site_timestamp ON public.user_site USING btree ("timestamp");

CREATE INDEX ix_user_site_user_id ON public.user_site USING btree (user_id);

CREATE INDEX ix_user_tool_action ON public.user_tool USING btree (action);

CREATE INDEX ix_user_tool_timestamp ON public.user_tool USING btree ("timestamp");

CREATE INDEX ix_user_tool_tool_id ON public.user_tool USING btree (tool_id);

CREATE INDEX ix_user_tool_user_id ON public.user_tool USING btree (user_id);

CREATE INDEX ix_user_user_relationship_type ON public.user_user USING btree (relationship_type);

CREATE INDEX ix_user_user_user_id1 ON public.user_user USING btree (user_id1);

CREATE INDEX ix_user_user_user_id2 ON public.user_user USING btree (user_id2);

CREATE UNIQUE INDEX ix_user_username ON public."user" USING btree (username);

CREATE INDEX ix_weather_cell_i ON public.weather USING btree (cell_i);

CREATE INDEX ix_weather_cell_i_cell_j_valid_at ON public.weather USING btree (cell_i, cell_j, valid_at);

CREATE INDEX ix_weather_cell_j ON public.weather USING btree (cell_j);

CREATE INDEX ix_weather_valid_at ON public.weather USING btree (valid_at);

CREATE UNIQUE INDEX uq_lfd_jobs_active_dedupe ON public.lfd_jobs USING btree (dedupe_key) WHERE ((status)::text = ANY ((ARRAY['pending'::character varying, 'running'::character varying])::text[]));

CREATE UNIQUE INDEX uq_user_site_one_excavator ON public.user_site USING btree (site_id) WHERE ((role)::text = 'excavator'::text);

CREATE UNIQUE INDEX uq_user_site_one_exhauster ON public.user_site USING btree (site_id) WHERE ((role)::text = 'exhauster'::text);

ALTER TABLE ONLY public.dinosaur
    ADD CONSTRAINT dinosaur_dinosaur_type_id_fkey FOREIGN KEY (dinosaur_type_id) REFERENCES public.dinosaur_type(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.dinosaur_knowledge_chunk
    ADD CONSTRAINT dinosaur_knowledge_chunk_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.dinosaur_knowledge_source(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.dinosaur_knowledge_doc
    ADD CONSTRAINT dinosaur_knowledge_doc_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.dinosaur_knowledge_source(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.fossil
    ADD CONSTRAINT fk_fossil_site_id FOREIGN KEY (site_id) REFERENCES public.site(site_id) ON DELETE SET NULL;

ALTER TABLE ONLY public.site
    ADD CONSTRAINT fk_site_site_type_id FOREIGN KEY (site_type_id) REFERENCES public.site_type(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.user_notification
    ADD CONSTRAINT fk_user_notification_site_id FOREIGN KEY (site_id) REFERENCES public.site(site_id) ON DELETE SET NULL;

ALTER TABLE ONLY public.user_tool
    ADD CONSTRAINT fk_user_tool_tool_id FOREIGN KEY (tool_id) REFERENCES public.tool(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.fossil
    ADD CONSTRAINT fossil_dinosaur_id_fkey FOREIGN KEY (dinosaur_id) REFERENCES public.dinosaur_type(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.game_config_release
    ADD CONSTRAINT game_config_release_activated_by_user_id_fkey FOREIGN KEY (activated_by_user_id) REFERENCES public."user"(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.game_config_release
    ADD CONSTRAINT game_config_release_revision_id_fkey FOREIGN KEY (revision_id) REFERENCES public.game_config_revision(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.game_config_revision
    ADD CONSTRAINT game_config_revision_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public."user"(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.tool_session_event
    ADD CONSTRAINT tool_session_event_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.tool_session(id);

ALTER TABLE ONLY public.tool_session_event
    ADD CONSTRAINT tool_session_event_site_id_fkey FOREIGN KEY (site_id) REFERENCES public.site(site_id);

ALTER TABLE ONLY public.tool_session
    ADD CONSTRAINT tool_session_tool_id_fkey FOREIGN KEY (tool_id) REFERENCES public.tool(id);

ALTER TABLE ONLY public.tool_session
    ADD CONSTRAINT tool_session_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);

ALTER TABLE ONLY public.tool
    ADD CONSTRAINT tool_tool_type_id_fkey FOREIGN KEY (tool_type_id) REFERENCES public.tool_type(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_device_token
    ADD CONSTRAINT user_device_token_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);

ALTER TABLE ONLY public.user_dinosaur
    ADD CONSTRAINT user_dinosaur_dinosaur_id_fkey FOREIGN KEY (dinosaur_id) REFERENCES public.dinosaur(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_dinosaur
    ADD CONSTRAINT user_dinosaur_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_fossil
    ADD CONSTRAINT user_fossil_fossil_id_fkey FOREIGN KEY (fossil_id) REFERENCES public.fossil(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_fossil
    ADD CONSTRAINT user_fossil_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_notification
    ADD CONSTRAINT user_notification_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public."user"(id);

ALTER TABLE ONLY public.user_notification
    ADD CONSTRAINT user_notification_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);

ALTER TABLE ONLY public.user_site
    ADD CONSTRAINT user_site_site_id_fkey FOREIGN KEY (site_id) REFERENCES public.site(site_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_site
    ADD CONSTRAINT user_site_source_session_id_fkey FOREIGN KEY (source_session_id) REFERENCES public.tool_session(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.user_site
    ADD CONSTRAINT user_site_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_tool
    ADD CONSTRAINT user_tool_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_user
    ADD CONSTRAINT user_user_action_user_id_fkey FOREIGN KEY (action_user_id) REFERENCES public."user"(id);

ALTER TABLE ONLY public.user_user
    ADD CONSTRAINT user_user_user_id1_fkey FOREIGN KEY (user_id1) REFERENCES public."user"(id);

ALTER TABLE ONLY public.user_user
    ADD CONSTRAINT user_user_user_id2_fkey FOREIGN KEY (user_id2) REFERENCES public."user"(id);
