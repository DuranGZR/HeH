// Auto-generated from FastAPI OpenAPI schema by backend/scripts/generate_contracts.py.
// Do not edit manually; re-run `uv run python scripts/generate_contracts.py`.

export interface LivenessResponse {
  readonly status: "ok";
}

export interface ReadinessResponse {
  readonly status: "ok" | "degraded";
  readonly version: string;
  readonly nlp_mode: "rules" | "shadow" | "hybrid";
  readonly mapping_snapshot: "bootstrap" | "ready";
  readonly db_status: "not_configured" | "ok" | "degraded";
}

export interface ApiErrorDetail {
  readonly field?: string | null;
  readonly reason: string;
  readonly code?: string | null;
}

export interface ApiErrorBody {
  readonly code: string;
  readonly message: string;
  readonly request_id: string;
  readonly details?: readonly ApiErrorDetail[];
}

export interface ApiErrorResponse {
  readonly error: ApiErrorBody;
}

export interface QuantityValueInput {
  readonly amount: number | string;
  readonly unit: "gb" | "tb" | "mb" | "kg" | "g" | "ml" | "l" | "cm" | "mm" | "in\u00e7" | "pa" | "db" | "saat" | "w" | "hz" | "mah" | "mp";
  readonly feature: string;
  readonly inclusive?: boolean;
}

export interface QuantityValueOutput {
  readonly amount: string;
  readonly unit: "gb" | "tb" | "mb" | "kg" | "g" | "ml" | "l" | "cm" | "mm" | "in\u00e7" | "pa" | "db" | "saat" | "w" | "hz" | "mah" | "mp";
  readonly feature: string;
  readonly inclusive?: boolean;
}

export interface PriceValueInput {
  readonly min_amount?: number | string | null;
  readonly max_amount?: number | string | null;
  readonly min_inclusive?: boolean;
  readonly max_inclusive?: boolean;
  readonly currency?: "TRY";
}

export interface PriceValueOutput {
  readonly min_amount?: string | null;
  readonly max_amount?: string | null;
  readonly min_inclusive?: boolean;
  readonly max_inclusive?: boolean;
  readonly currency?: "TRY";
}

export interface SearchCriterionNodeInput {
  readonly id: string;
  readonly field: "category" | "brand" | "color" | "size" | "gender" | "price" | "material" | "attribute" | "model" | "sorting" | "unparsed";
  readonly operator: "eq" | "in" | "not_in" | "gte" | "lte" | "between";
  readonly value: string | readonly string[] | PriceValueInput | QuantityValueInput;
  readonly display_label: string;
  readonly required?: boolean;
  readonly polarity?: "positive" | "negative";
  readonly modality?: "must" | "should" | "must_not";
  readonly explicit?: boolean;
  readonly provenance?: "rule" | "ml_candidate" | "user_edit";
  readonly confidence?: number;
  readonly source_span?: string | null;
  readonly span_start?: number | null;
  readonly span_end?: number | null;
  readonly unit?: string | null;
}

export interface SearchCriterionNodeOutput {
  readonly id: string;
  readonly field: "category" | "brand" | "color" | "size" | "gender" | "price" | "material" | "attribute" | "model" | "sorting" | "unparsed";
  readonly operator: "eq" | "in" | "not_in" | "gte" | "lte" | "between";
  readonly value: string | readonly string[] | PriceValueOutput | QuantityValueOutput;
  readonly display_label: string;
  readonly required?: boolean;
  readonly polarity?: "positive" | "negative";
  readonly modality?: "must" | "should" | "must_not";
  readonly explicit?: boolean;
  readonly provenance?: "rule" | "ml_candidate" | "user_edit";
  readonly confidence?: number;
  readonly source_span?: string | null;
  readonly span_start?: number | null;
  readonly span_end?: number | null;
  readonly unit?: string | null;
}

export interface ConstraintGroup {
  readonly operator: "all_of" | "any_of" | "not";
  readonly criterion_ids: readonly string[];
}

export interface CriterionReplacementInput {
  readonly relation?: "replaces";
  readonly previous: SearchCriterionNodeInput;
  readonly replacement_id: string;
  readonly marker: "pardon" | "demek istedim";
  readonly marker_start: number;
  readonly marker_end: number;
}

export interface CriterionReplacementOutput {
  readonly relation?: "replaces";
  readonly previous: SearchCriterionNodeOutput;
  readonly replacement_id: string;
  readonly marker: "pardon" | "demek istedim";
  readonly marker_start: number;
  readonly marker_end: number;
}

export interface CriterionRelation {
  readonly kind: "conditional" | "fallback_to" | "model_of" | "compatible_with" | "attribute_of";
  readonly source_id: string;
  readonly target_id: string;
}

export interface ClarificationOption {
  readonly id: string;
  readonly label: string;
}

export interface SearchExpressionInput {
  readonly operator: "criterion" | "all_of" | "any_of" | "not";
  readonly criterion_id?: string | null;
  readonly children?: readonly SearchExpressionInput[];
}

export interface SearchExpressionOutput {
  readonly operator: "criterion" | "all_of" | "any_of" | "not";
  readonly criterion_id?: string | null;
  readonly children?: readonly SearchExpressionOutput[];
}

export interface SearchIntentV2Input {
  readonly schema_version?: "2.0.0" | "2.1.0" | "2.2.0";
  readonly ontology_version?: string;
  readonly span_coordinate_space?: "normalized_query";
  readonly intent_type?: "product_search" | "refine_search" | "unsupported" | "ambiguous";
  readonly raw_query: string;
  readonly normalized_query: string;
  readonly locale?: "tr-TR";
  readonly input_source?: "text" | "voice";
  readonly category_key?: string | null;
  readonly criteria?: readonly SearchCriterionNodeInput[];
  readonly logic_groups?: readonly ConstraintGroup[];
  readonly expression?: SearchExpressionInput | null;
  readonly replacements?: readonly CriterionReplacementInput[];
  readonly relations?: readonly CriterionRelation[];
}

export interface SearchIntentV2Output {
  readonly schema_version?: "2.0.0" | "2.1.0" | "2.2.0";
  readonly ontology_version?: string;
  readonly span_coordinate_space?: "normalized_query";
  readonly intent_type?: "product_search" | "refine_search" | "unsupported" | "ambiguous";
  readonly raw_query: string;
  readonly normalized_query: string;
  readonly locale?: "tr-TR";
  readonly input_source?: "text" | "voice";
  readonly category_key?: string | null;
  readonly criteria?: readonly SearchCriterionNodeOutput[];
  readonly logic_groups?: readonly ConstraintGroup[];
  readonly expression?: SearchExpressionOutput | null;
  readonly replacements?: readonly CriterionReplacementOutput[];
  readonly relations?: readonly CriterionRelation[];
}

export interface LinkFilterItem {
  readonly criterion_id: string;
  readonly field: "category" | "brand" | "color" | "size" | "gender" | "price" | "material" | "attribute" | "model" | "sorting" | "unparsed";
  readonly label: string;
  readonly operator: "eq" | "in" | "not_in" | "gte" | "lte" | "between";
  readonly status: "FILTER_VERIFIED" | "WEB_VERIFIED_PENDING_MOBILE" | "QUERY_ONLY" | "UNSUPPORTED" | "UNKNOWN";
  readonly url_param?: string | null;
  readonly url_value?: string | null;
  readonly reason: string;
  readonly evidence_ref?: string | null;
}

export interface SearchGuidance {
  readonly state: "ready" | "partial" | "clarify";
  readonly code: "complete" | "partial_support" | "category_choice" | "ambiguous_conditions" | "unknown_product";
  readonly summary: string;
  readonly question?: string | null;
  readonly criterion_ids?: readonly string[];
  readonly options?: readonly ClarificationOption[];
}

export interface LinkResolution {
  readonly provider?: "trendyol";
  readonly url: string;
  readonly route_strategy: "canonical_search_query" | "verified_facet_path";
  readonly mapping_version: string;
  readonly applied_filters?: readonly LinkFilterItem[];
  readonly query_only?: readonly LinkFilterItem[];
  readonly unsupported?: readonly LinkFilterItem[];
  readonly warning_level?: "none" | "partial" | "critical";
  readonly verification_notice: string;
  readonly verified_at?: string | null;
  readonly guidance?: SearchGuidance | null;
  readonly search_text?: string | null;
}

export interface SearchParseRequest {
  readonly text: string;
  readonly locale?: "tr-TR";
  readonly input_source?: "text" | "voice";
  readonly intent_schema_version?: "2.0.0" | "2.1.0" | "2.2.0";
  readonly client_request_id?: string | null;
}

export interface SearchParseResponse {
  readonly request_id: string;
  readonly parser_version: string;
  readonly onnx_model_version?: string | null;
  readonly nlp_mode: "rules" | "shadow" | "hybrid";
  readonly intent: SearchIntentV2Output;
  readonly confidence_state: "high" | "review_required" | "abstain";
  readonly warnings?: readonly string[];
  readonly resolution: LinkResolution;
}

export interface SearchResolveRequest {
  readonly intent: SearchIntentV2Input;
  readonly mapping_version?: string | null;
  readonly client_request_id?: string | null;
  readonly choice_id?: string | null;
}

export interface SearchResolveResponse {
  readonly request_id: string;
  readonly intent: SearchIntentV2Output;
  readonly resolution: LinkResolution;
  readonly warnings?: readonly string[];
}

export interface CategoryCapabilitySummary {
  readonly category_key: string;
  readonly display_name: string;
  readonly status: "FILTER_VERIFIED" | "WEB_VERIFIED_PENDING_MOBILE" | "QUERY_ONLY" | "UNSUPPORTED" | "UNKNOWN";
  readonly supports_brand_or: boolean;
  readonly supports_color: boolean;
  readonly supports_size: boolean;
  readonly negative_supported?: false;
}

export interface ProviderCapabilitiesResponse {
  readonly provider?: "trendyol";
  readonly mapping_version: string;
  readonly long_tail_policy?: "prc_plus_q";
  readonly showcase_categories: readonly CategoryCapabilitySummary[];
}

export interface AccountExport {
  readonly schema_version?: "1.0";
  readonly account: AccountProfile;
  readonly history: readonly CloudSearch[];
}

export interface AccountProfile {
  readonly id: string;
  readonly history_sync_enabled: boolean;
  readonly theme_preference: "system" | "light" | "dark";
  readonly deletion_pending: boolean;
}

export interface CloudSearch {
  readonly id: string;
  readonly client_id: string;
  readonly intent: SearchIntentV2Output;
  readonly mapping_version: string;
  readonly parser_version: string;
  readonly created_at: string;
}

export interface CloudSearchInput {
  readonly client_id: string;
  readonly intent: SearchIntentV2Input;
  readonly mapping_version: string;
  readonly parser_version?: string;
  readonly created_at: string;
}

export interface DeleteAccountInput {
  readonly confirm: true;
}

export interface DeletionReceipt {
  readonly status: "pending" | "completed";
}

export interface HistoryResponse {
  readonly items: readonly CloudSearch[];
}

export interface PreferencesUpdate {
  readonly history_sync_enabled: boolean;
  readonly theme_preference?: "system" | "light" | "dark";
}
