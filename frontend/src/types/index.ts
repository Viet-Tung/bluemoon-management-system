export type RoleCode = 'ADMIN' | 'BQT' | 'ACCOUNTANT' | 'TREASURER' | 'RESIDENT';

export interface Role {
  id: number;
  code: RoleCode;
  name: string;
  description?: string | null;
}

export interface User {
  id: number;
  username: string;
  full_name: string;
  email?: string | null;
  phone?: string | null;
  role: Role;
  household_id?: number | null;
  is_active: boolean;
  must_change_password?: boolean;
  locked_until?: string | null;
  last_login_at?: string | null;
}

export interface UserWithTempPassword extends User {
  temporary_password: string;
}

export interface Apartment {
  id: number;
  code: string;
  address: string;
  floor: number;
  area_m2: number;
  status: 'ACTIVE' | 'INACTIVE';
  note?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Household {
  id: number;
  household_code: string;
  status: 'ACTIVE' | 'INACTIVE';
  contact_phone?: string | null;
  contact_email?: string | null;
  note?: string | null;
  apartment_id?: number | null;
  apartment_code?: string | null;
  floor?: number | null;
  area_m2?: number | null;
  head_resident_id?: number | null;
  head_name?: string | null;
  head_phone?: string | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ResidentAccount {
  username: string;
  temporary_password: string;
}

export interface HouseholdCreated extends Household {
  resident_account?: ResidentAccount | null;
}

export interface HouseholdDeactivate {
  reason: string;
  confirm_with_debt?: boolean;
  confirm_with_balance?: boolean;
}

export interface HeadMemberRelationUpdate {
  resident_id: number;
  relationship_to_head: string;
}

export interface HouseholdChangeHead {
  new_head_resident_id: number;
  effective_date: string;
  reason?: string;
  member_relationship_updates?: HeadMemberRelationUpdate[];
}

export interface HouseholdHeadCreate {
  full_name: string;
  date_of_birth: string;
  gender: Gender | string;
  cccd?: string | null;
  no_cccd_reason?: string | null;
  permanent_address: string;
  phone?: string | null;
  email?: string | null;
  relationship_to_head?: string;
  is_head?: boolean;
}

export interface HouseholdTransferNewHousehold {
  household_code: string;
  contact_phone: string;
  contact_email?: string | null;
  note?: string | null;
  head: HouseholdHeadCreate;
}

export interface HouseholdTransferRequest {
  new_household: HouseholdTransferNewHousehold;
  effective_date: string;
  reason?: string | null;
}

export type FeeGroup = 'MANAGEMENT' | 'PARKING' | 'UTILITY' | 'OTHER';
export type CalcMethod = 'PER_M2' | 'PER_HOUSEHOLD' | 'PER_PERSON' | 'PER_VEHICLE' | 'METERED';
export type VehicleType = 'MOTORBIKE' | 'CAR' | 'BICYCLE';
export type FeeCycle = 'MONTHLY' | 'QUARTERLY' | 'YEARLY';
export type FeeStatus = 'ACTIVE' | 'INACTIVE';

export interface FeeType {
  id: number;
  code: string;
  name: string;
  fee_group: FeeGroup;
  calc_method: CalcMethod;
  unit_label: string;
  vehicle_type?: VehicleType | null;
  is_mandatory: boolean;
  is_pass_through: boolean;
  provider_id?: number | null;
  cycle: FeeCycle;
  due_day?: number | null;
  status: FeeStatus;
  description?: string | null;
  current_unit_price?: number | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  user_id?: number | null;
  username?: string | null;
  user_full_name?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  old_value?: Record<string, any> | null;
  new_value?: Record<string, any> | null;
  reason?: string | null;
  ip_address?: string | null;
  user_agent?: string | null;
  created_at: string;
}

export type BackupJobType = 'BACKUP' | 'RESTORE';
export type BackupTriggerType = 'MANUAL' | 'SCHEDULED';
export type BackupStatus = 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED';

export interface BackupJob {
  id: number;
  job_type: BackupJobType;
  trigger_type: BackupTriggerType;
  source_backup_id?: number | null;
  status: BackupStatus;
  requested_by?: number | null;
  requested_at: string;
  finished_at?: string | null;
  size_bytes?: number | null;
  storage_location?: string | null;
  expires_at?: string | null;
  error_message?: string | null;
}

export interface BackupPolicy {
  cron_schedule: string;
  retention_days: number;
  storage_target: string;
  enabled: boolean;
  updated_at?: string | null;
}

export interface BackupPolicyUpdate {
  cron_schedule?: string;
  retention_days?: number;
  storage_target?: string;
  enabled?: boolean;
}

export interface Page<T> {
  page: number;
  page_size: number;
  total: number;
  total_pages?: number;
  items: T[];
}

export interface ApiErrorDetail {
  field?: string;
  message: string;
  row?: number;
}

// ==========================================
// SPRINT 2 DOMAIN TYPES
// ==========================================

export type Gender = 'NAM' | 'NU' | 'KHAC';
export type ResidenceStatus = 'THUONG_TRU' | 'TAM_VANG' | 'DA_CHUYEN_DI' | 'DA_QUA_DOI';

export interface Resident {
  id: number;
  household_id: number;
  full_name: string;
  date_of_birth: string;
  gender: Gender | string;
  cccd?: string | null;
  no_cccd_reason?: string | null;
  permanent_address?: string | null;
  phone?: string | null;
  email?: string | null;
  relationship_to_head?: string | null;
  is_head: boolean;
  residence_status: ResidenceStatus | string;
  status_effective_date?: string | null;
  status_reason?: string | null;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface ImportPreviewResult {
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  errors: ApiErrorDetail[];
}

export interface ImportResult {
  total_rows: number;
  imported_rows: number;
  households_created?: number;
  residents_created?: number;
  created_accounts?: ResidentAccount[];
}

export interface FeeTierRate {
  tier_order: number;
  from_qty: number;
  to_qty?: number | null;
  unit_price: number;
}

export interface FeeRate {
  id: number;
  fee_type_id: number;
  unit_price?: number | null;
  tier_rates?: FeeTierRate[] | null;
  effective_from: string;
  effective_to?: string | null;
  created_by?: number | null;
  created_at: string;
}

export type DiscountType = 'PERCENT' | 'AMOUNT';
export type ExemptionStatus = 'PENDING' | 'ACTIVE' | 'EXPIRED' | 'REVOKED';

export interface FeeExemption {
  id: number;
  household_id: number;
  fee_type_id: number;
  household_code?: string | null;
  fee_name?: string | null;
  discount_type: DiscountType;
  discount_value: number;
  reason: string;
  decision_no?: string | null;
  created_by?: number | null;
  approved_by?: number | null;
  approved_at?: string | null;
  revoked_by?: number | null;
  revoked_at?: string | null;
  revoke_reason?: string | null;
  valid_from: string;
  valid_to?: string | null;
  status: ExemptionStatus;
  created_at: string;
  updated_at: string;
}

export interface FeeExemptionPage extends Page<FeeExemption> {
  total_exempted_amount?: number | null;
}

export type VehicleStatus = 'ACTIVE' | 'INACTIVE';

export interface Vehicle {
  id: number;
  household_id: number;
  plate_number?: string | null;
  vehicle_type: VehicleType;
  brand?: string | null;
  color?: string | null;
  status: VehicleStatus;
  registered_date: string;
  unregistered_date?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export type BillingPeriodStatus = 'DRAFT' | 'OPEN' | 'CLOSED';
export type InvoiceStatus = 'UNPAID' | 'PARTIAL' | 'PAID' | 'OVERDUE';

export interface BillingPeriod {
  id: number;
  period_month: string;
  name: string;
  cycle: FeeCycle;
  due_date: string;
  status: BillingPeriodStatus;
  generated_at?: string | null;
  closed_at?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface GenerateResult {
  households_processed: number;
  invoices_created: number;
  total_fee_amount: number;
}

export interface InvoiceItem {
  id: number;
  invoice_id: number;
  fee_type_id: number;
  fee_name: string;
  quantity: number;
  unit_price: number;
  gross_amount: number;
  discount_amount: number;
  net_amount: number;
  credit_applied: number;
  paid_amount: number;
  description?: string | null;
  exemption_reason?: string | null;
}

export interface Invoice {
  id: number;
  billing_period_id?: number | null;
  household_id: number;
  household_code: string;
  apartment_id?: number | null;
  apartment_code?: string | null;
  apartment_area: number;
  fee_amount: number;
  discount_amount: number;
  previous_debt: number;
  credit_applied: number;
  total_due: number;
  paid_amount: number;
  status: InvoiceStatus;
  due_date?: string | null;
  days_overdue: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface InvoiceDetail extends Invoice {
  items: InvoiceItem[];
}

export interface UtilityTierBreakdown {
  tier_order: number;
  from_qty: number;
  to_qty?: number | null;
  quantity: number;
  unit_price: number;
  amount: number;
}

export interface UtilityReading {
  id: number;
  household_id: number;
  household_code?: string | null;
  provider_id?: number | null;
  provider_name?: string | null;
  fee_type_id: number;
  fee_name?: string | null;
  billing_month: string;
  previous_index: number;
  current_index: number;
  consumption: number;
  unit_price?: number | null;
  tier_breakdown?: UtilityTierBreakdown[] | null;
  amount: number;
  recorded_by?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export type UtilitySubscriptionStatus = 'ACTIVE' | 'INACTIVE';

export interface UtilitySubscription {
  id: number;
  household_id: number;
  provider_id: number;
  fee_type_id: number;
  package_name?: string | null;
  monthly_fee: number;
  effective_from: string;
  status: UtilitySubscriptionStatus;
  household_code?: string | null;
  provider_name?: string | null;
  created_at?: string | null;
}

export type UtilityBillStatus = 'UNPAID' | 'PARTIAL' | 'PAID';

export interface UtilityBill {
  id: number;
  household_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  provider_id: number;
  provider_name?: string | null;
  fee_type_id: number;
  fee_name?: string | null;
  service_type: ServiceType;
  billing_month: string;
  reading_id?: number | null;
  subscription_id?: number | null;
  package_name?: string | null;
  consumption?: number | null;
  tier_breakdown?: UtilityTierBreakdown[] | null;
  amount: number;
  paid_amount: number;
  outstanding: number;
  status: UtilityBillStatus;
  due_date?: string | null;
  created_at?: string | null;
}

export interface UtilityBillGenerateResult {
  bills_created: number;
  total_amount: number;
}

export interface UtilityPaymentAllocation {
  utility_bill_id: number;
  amount: number;
}

export interface UtilityPayment {
  id: number;
  receipt_no: string;
  household_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  provider_id: number;
  provider_name?: string | null;
  billing_month?: string | null;
  paid_at: string;
  amount: number;
  method: PaymentMethod;
  reference_no?: string | null;
  collected_by: number;
  collector_name?: string | null;
  status: PaymentStatus;
  cancel_reason?: string | null;
  cancelled_by?: number | null;
  cancelled_at?: string | null;
  print_count: number;
  note?: string | null;
  allocations?: UtilityPaymentAllocation[];
  created_at?: string | null;
}

export type SearchEntityType = 'HOUSEHOLD' | 'APARTMENT' | 'RESIDENT' | 'VEHICLE' | 'FEE_TYPE';

export interface SearchHit {
  entity_type: SearchEntityType;
  entity_id: number;
  household_id?: number | null;
  title: string;
  subtitle?: string | null;
}

export interface SearchResult {
  items: SearchHit[];
}

// ==========================================
// SPRINT 3 DOMAIN TYPES
// ==========================================

export type ResidencyEventType =
  | 'CHUYEN_DEN'
  | 'CHUYEN_DI'
  | 'SINH'
  | 'QUA_DOI'
  | 'TAM_TRU'
  | 'TAM_VANG'
  | 'TRO_VE';

export type ResidencyEventCreateType =
  | 'CHUYEN_DEN'
  | 'CHUYEN_DI'
  | 'SINH'
  | 'QUA_DOI';

export interface ResidencyEvent {
  id: number;
  resident_id?: number | null;
  temporary_residence_id?: number | null;
  event_type: ResidencyEventType;
  effective_date: string;
  reason?: string | null;
  created_by?: number | null;
  created_at: string;
  resident_name?: string | null;
  created_by_name?: string | null;
}

export type TemporaryStayStatus = 'ACTIVE' | 'EXPIRED' | 'ENDED';

export interface TemporaryStay {
  id: number;
  household_id: number;
  apartment_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  full_name: string;
  date_of_birth?: string | null;
  gender?: Gender | string | null;
  cccd?: string | null;
  no_cccd_reason?: string | null;
  phone?: string | null;
  permanent_address: string;
  start_date: string;
  end_date: string;
  status: TemporaryStayStatus;
  note?: string | null;
  created_at: string;
  updated_at: string;
}

export type TemporaryAbsenceStatus = 'ACTIVE' | 'EXPIRED' | 'ENDED' | 'RETURNED';

export interface TemporaryAbsence {
  id: number;
  resident_id: number;
  resident_name?: string | null;
  household_id?: number | null;
  household_code?: string | null;
  start_date: string;
  end_date: string;
  destination?: string | null;
  reason?: string | null;
  status: TemporaryAbsenceStatus;
  returned_date?: string | null;
  created_at: string;
  updated_at: string;
}

export type ExpiringStayType = 'TAM_TRU' | 'TAM_VANG';

export interface ExpiringStay {
  stay_type: ExpiringStayType;
  record_id: number;
  household_id: number;
  household_code?: string | null;
  full_name: string;
  end_date: string;
  days_left: number;
  is_overdue: boolean;
  days_overdue: number;
}

export type ResidencyReportStatus =
  | 'THUONG_TRU'
  | 'TAM_TRU'
  | 'TAM_VANG'
  | 'DA_CHUYEN_DI'
  | 'DA_QUA_DOI';

export interface ResidencyReportRow {
  resident_id?: number | null;
  household_code: string;
  apartment_code?: string | null;
  full_name: string;
  date_of_birth?: string | null;
  gender?: Gender | string | null;
  cccd?: string | null;
  relationship_to_head?: string | null;
  residence_status: ResidencyReportStatus;
  permanent_address?: string | null;
  event_type?: ResidencyEventType | null;
  effective_date?: string | null;
}

export interface ResidencyReport {
  from_date: string;
  to_date: string;
  permanent_count: number;
  temporary_stay_count: number;
  temporary_absence_count: number;
  increase_count: number;
  decrease_count: number;
  items: ResidencyReportRow[];
}

export interface PortalHousehold {
  household: Household;
  residents: Resident[];
  temporary_stays?: TemporaryStay[];
  temporary_absences?: TemporaryAbsence[];
  residency_events?: ResidencyEvent[];
  vehicles?: Vehicle[];
}

export interface EvidenceUploadResult {
  file_url: string;
  file_name: string;
}

export type ChangeRequestType = 'UPDATE_RESIDENT' | 'ADD_RESIDENT' | 'UPDATE_HOUSEHOLD';
export type ChangeRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED';

export interface ChangeRequest {
  id: number;
  household_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  resident_id?: number | null;
  requested_by: number;
  request_type: ChangeRequestType;
  proposed_data: Record<string, any>;
  evidence_files?: string[];
  status: ChangeRequestStatus;
  reject_reason?: string | null;
  reviewed_by?: number | null;
  reviewed_at?: string | null;
  created_at: string;
}

export type ServiceType = 'ELECTRIC' | 'WATER' | 'INTERNET' | 'OTHER';

export interface ServiceProvider {
  id: number;
  name: string;
  service_type: ServiceType;
  contact?: string | null;
  is_active: boolean;
}

export type ProviderSettlementStatus = 'PENDING' | 'RECONCILED';

export interface ProviderSettlement {
  id: number;
  provider_id: number;
  provider_name?: string | null;
  billing_month: string;
  total_collected: number;
  amount_remitted: number;
  amount_to_remit: number;
  remitted_date?: string | null;
  status: ProviderSettlementStatus;
  note?: string | null;
}

export type PaymentMethod = 'CASH' | 'BANK_TRANSFER';
export type PaymentStatus = 'VALID' | 'CANCELLED';
export type DebtStatus = 'UNPAID' | 'PARTIAL' | 'OVERDUE';

export interface DebtItem {
  invoice_id: number;
  invoice_item_id: number;
  billing_period_id: number;
  period_month: string;
  fee_type_id: number;
  fee_name: string;
  net_amount: number;
  credit_applied: number;
  paid_amount: number;
  outstanding: number;
  status: string;
  due_date: string;
  days_overdue: number;
}

export interface CashierHousehold {
  household_id: number;
  household_code: string;
  apartment_code?: string | null;
  head_name?: string | null;
  head_phone?: string | null;
  total_debt: number;
  credit_balance: number;
  unpaid_items: DebtItem[];
  total_utility_debt: number;
  unpaid_utility_bills: UtilityBill[];
}

export interface PaymentAllocation {
  invoice_item_id: number;
  amount: number;
}

export interface Payment {
  id: number;
  receipt_no: string;
  household_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  head_name?: string | null;
  paid_at: string;
  amount: number;
  allocated_amount: number;
  credit_amount: number;
  method: PaymentMethod;
  reference_no?: string | null;
  collected_by: number;
  collector_name?: string | null;
  status: PaymentStatus;
  cancel_reason?: string | null;
  cancelled_by?: number | null;
  cancelled_at?: string | null;
  print_count: number;
  note?: string | null;
  allocations?: PaymentAllocation[];
  created_at: string;
}

export type CreditEntryType = 'OVERPAYMENT' | 'APPLIED' | 'REVERSAL' | 'ADJUSTMENT';

export interface CreditEntry {
  id: number;
  entry_type: CreditEntryType;
  amount: number;
  payment_id?: number | null;
  invoice_id?: number | null;
  note?: string | null;
  created_at: string;
}

export interface HouseholdCredit {
  household_id: number;
  credit_balance: number;
  entries?: CreditEntry[];
}

export interface DebtRow {
  household_id: number;
  household_code: string;
  apartment_code?: string | null;
  head_name?: string | null;
  head_phone?: string | null;
  total_debt: number;
  unpaid_periods: number;
  paid_amount: number;
  due_date?: string | null;
  days_overdue: number;
  is_overdue: boolean;
  status: DebtStatus;
}

export interface DebtReport {
  rows: DebtRow[];
  total_debt: number;
}

export type DonationCampaignStatus = 'ACTIVE' | 'CLOSED';

export interface DonationCampaign {
  id: number;
  code: string;
  name: string;
  description?: string | null;
  start_date: string;
  end_date: string;
  status: DonationCampaignStatus;
  total_collected: number;
  donation_count: number;
  created_at: string;
}

export interface Donation {
  id: number;
  campaign_id: number;
  campaign_name?: string | null;
  household_id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  voucher_no: string;
  amount: number;
  donated_at: string;
  method: PaymentMethod;
  reference_no?: string | null;
  collected_by: number;
  collector_name?: string | null;
  status: PaymentStatus;
  cancel_reason?: string | null;
  cancelled_by?: number | null;
  cancelled_at?: string | null;
  print_count: number;
  note?: string | null;
  created_at: string;
}

// ==========================================
// SPRINT 4 DOMAIN TYPES (DASHBOARD, REPORTS, PORTAL FINANCE)
// ==========================================

export type RevenueCategory =
  | 'MANDATORY_FEE'
  | 'UTILITY_PASS_THROUGH'
  | 'VOLUNTARY_DONATION';

export type RevenueGroupBy =
  | 'month'
  | 'fee_type'
  | 'fee_group'
  | 'revenue_category';

export interface RevenueRow {
  period_month?: string | null;
  revenue_category: RevenueCategory;
  fee_type_id?: number | null;
  fee_code?: string | null;
  fee_name?: string | null;
  fee_group?: FeeGroup | null;
  campaign_id?: number | null;
  campaign_name?: string | null;
  receivable?: number | null;
  collected: number;
}

export interface RevenueReport {
  rows: RevenueRow[];
  total_receivable: number;
  total_collected: number;
  management_collected: number;
  utility_collected: number;
  donation_collected: number;
  paid_households_count?: number | null;
  partial_households_count?: number | null;
  unpaid_households_count?: number | null;
  total_debt?: number | null;
  collection_rate_pct?: number | null;
}

export interface CountBucket {
  key: string;
  count: number;
}

export interface DemographicsReport {
  total_households: number;
  total_residents: number;
  by_gender: CountBucket[];
  by_age_group: CountBucket[];
  by_residence_status: CountBucket[];
}

export interface Dashboard {
  total_households?: number | null;
  total_residents?: number | null;
  current_period?: BillingPeriod | null;
  receivable_current_period: number;
  collected_current_period: number;
  total_debt: number;
  expiring_stays_count?: number | null;
  pending_change_requests?: number | null;
  collection_rate_pct: number;
  monthly_revenue: RevenueRow[];
  expiring_stays?: ExpiringStay[] | null;
}

export interface DonationSettlementRow {
  campaign_id: number;
  campaign_code: string;
  campaign_name: string;
  start_date?: string | null;
  end_date?: string | null;
  status: DonationCampaignStatus;
  contributing_households: number;
  valid_voucher_count: number;
  total_collected: number;
}

export interface DonationSettlementReport {
  rows: DonationSettlementRow[];
  grand_total_collected: number;
}

export interface PortalInvoicePage extends Page<Invoice> {
  total_debt: number;
  credit_balance: number;
}
