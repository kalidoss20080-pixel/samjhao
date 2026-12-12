export type LanguageCode = 'en' | 'ta' | 'hi' | 'or';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: 'citizen' | 'helper' | 'admin';
  preferred_language: LanguageCode;
  phone_masked?: string | null;
}

export interface ExplanationSection {
  key: string;
  heading: string;
  content: string;
}

export interface LanguageExplanation {
  language: LanguageCode;
  sections: ExplanationSection[];
}

export interface RagSource {
  rule_id: string;
  scheme_name: string;
  issuing_department: string;
  source_name: string;
  official_url: string;
  secondary_url?: string;
  published_date: string;
  is_outdated: boolean;
  age_days: number;
  freshness_note: string;
  summary: string;
  eligibility_and_rules: string[];
  required_documents: string[];
  official_contact_office: string;
  vector_similarity: number;
  match_score: number;
}

export interface ActionStep {
  id: number;
  step_order: number;
  title: string;
  description: string;
  required_documents: string[];
  source_reference?: string;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  deadline_text?: string;
  completed: boolean;
  completed_at?: string | null;
}

export interface NoticeReply {
  id: number;
  subject: string;
  draft_text: string;
  explanation_local?: string;
  language: LanguageCode;
  user_approved: boolean;
  submitted_demo_mode: boolean;
  demo_submission_ref?: string | null;
  submitted_at?: string | null;
  created_at?: string | null;
}

export interface TimelineEvent {
  id: number;
  status: string;
  title: string;
  description?: string;
  actor_role: string;
  actor_name: string;
  created_at?: string | null;
}

export interface ConfidenceBreakdown {
  ocr_extraction: number;
  notice_classification: number;
  scheme_identification: number;
  rule_matching: number;
  scoring_note?: string;
}

export interface NoticeCase {
  id: number;
  case_id: string;
  case_access_token?: string;
  preferred_language: LanguageCode;
  source_type: string;
  original_filename?: string | null;
  has_uploaded_file: boolean;
  file_deleted: boolean;
  file_expires_at?: string | null;
  consent_given: boolean;
  consent_timestamp?: string | null;
  status: string;
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT';
  detected_language?: string;
  scheme_name?: string;
  notice_category?: string;
  beneficiary_name?: string;
  application_number?: string;
  issuing_department?: string;
  hold_or_rejection_reason?: string;
  deadline_text?: string;
  deadline_status?: string;
  confidence: ConfidenceBreakdown;
  escalation_triggered: boolean;
  escalation_reasons: string[];
  rule_verification_status: 'verified' | 'outdated_source' | 'unavailable';
  processing_time_ms: number;
  human_reviewed: boolean;
  helper_comments?: string | null;
  review_decision?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  raw_ocr_text_masked?: string;
  ocr_engine_used?: string;
  important_dates?: Array<{ raw: string; iso: string; context: string; is_deadline: boolean }>;
  required_documents?: string[];
  recommended_action?: string;
  rag_sources?: RagSource[];
  explanations?: {
    preferred_language: LanguageCode;
    reasoning_engine: string;
    llm_enhanced_summary?: string | null;
    simplified_english: LanguageExplanation;
    local_languages: Record<LanguageCode, LanguageExplanation>;
    highlights: Array<{ label: string; value: string }>;
    why_samjhao_says_this: {
      title: string;
      extracted_evidence: string[];
      relevant_official_rule: string;
      matching_explanation: string;
      supporting_sources: Array<{
        source_name: string;
        official_url: string;
        published_date: string;
        is_outdated: boolean;
        freshness_note: string;
      }>;
      unverified_information: string[];
    };
    helper_verified_note?: string;
  };
  action_plan?: ActionStep[];
  replies?: NoticeReply[];
  timeline?: TimelineEvent[];
}

export interface AnalyticsSummary {
  total_cases: number;
  processed_successfully: number;
  awaiting_verification: number;
  resolved: number;
  avg_processing_time_ms: number;
  ocr_failure_rate: number;
  human_escalation_rate: number;
  category_distribution: Array<{ name: string; count: number }>;
  language_distribution: Array<{ name: string; count: number }>;
  deadline_alerts: { urgent: number; overdue: number; conflict: number };
}

export interface SampleNotice {
  id: string;
  title: string;
  category: string;
  language_hint: string;
  source_type: string;
  filename?: string | null;
  text: string;
}
