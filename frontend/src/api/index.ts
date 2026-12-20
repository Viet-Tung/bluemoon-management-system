import {
  Apartment,
  AuditLog,
  BackupJob,
  BackupPolicy,
  BackupPolicyUpdate,
  BillingPeriod,
  CashierHousehold,
  ChangeRequest,
  ChangeRequestType,
  Dashboard,
  DebtReport,
  DebtStatus,
  DemographicsReport,
  DiscountType,
  Donation,
  DonationCampaign,
  DonationSettlementReport,
  EvidenceUploadResult,
  ExpiringStay,
  FeeExemption,
  FeeExemptionPage,
  FeeRate,
  FeeTierRate,
  FeeType,
  Gender,
  GenerateResult,
  HeadMemberRelationUpdate,
  Household,
  HouseholdCreated,
  HouseholdCredit,
  HouseholdDeactivate,
  HouseholdTransferRequest,
  ImportPreviewResult,
  ImportResult,
  Invoice,
  InvoiceDetail,
  Page,
  Payment,
  PaymentAllocation,
  PaymentMethod,
  PortalHousehold,
  PortalInvoicePage,
  ProviderSettlement,
  ResidencyEvent,
  ResidencyEventCreateType,
  ResidencyReport,
  Resident,
  RevenueGroupBy,
  RevenueReport,
  Role,
  SearchResult,
  ServiceProvider,
  ServiceType,
  TemporaryAbsence,
  TemporaryStay,
  User,
  UserWithTempPassword,
  UtilityBill,
  UtilityBillGenerateResult,
  UtilityPayment,
  UtilityPaymentAllocation,
  UtilityReading,
  UtilitySubscription,
  Vehicle,
  VehicleType,
} from '../types';

export class ApiError extends Error {
  code: string;
  status: number;
  details: any[];

  constructor(code: string, message: string, status: number = 400, details: any[] = []) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export class ApiClient {
  private static token: string | null = localStorage.getItem('bluemoon_token');
  private static onUnauthorized: (() => void) | null = null;
  private static onPasswordChangeRequired: (() => void) | null = null;

  static setOnUnauthorized(cb: (() => void) | null) {
    this.onUnauthorized = cb;
  }

  static setOnPasswordChangeRequired(cb: (() => void) | null) {
    this.onPasswordChangeRequired = cb;
  }

  static async fetchAllPages<T>(
    fetcher: (page: number, pageSize: number) => Promise<{ items: T[]; total: number }>,
    pageSize: number = 100,
    maxPages: number = 50
  ): Promise<T[]> {
    const first = await fetcher(1, pageSize);
    const items = [...(first.items || [])];
    const total = first.total ?? items.length;
    const totalPages = Math.min(Math.ceil(total / pageSize), maxPages);
    for (let page = 2; page <= totalPages; page++) {
      const next = await fetcher(page, pageSize);
      if (!next.items || next.items.length === 0) break;
      items.push(...next.items);
    }
    return items;
  }

  static setToken(token: string | null) {
    this.token = token;
    if (token) {
      localStorage.setItem('bluemoon_token', token);
    } else {
      localStorage.removeItem('bluemoon_token');
    }
  }

  static getToken(): string | null {
    if (!this.token) {
      this.token = localStorage.getItem('bluemoon_token');
    }
    return this.token;
  }

  /**
   * Core fetch wrapper with Bearer auth, AbortController timeout, and standardized error handling.
   */
  private static async executeFetch(
    endpoint: string,
    options: RequestInit = {},
    timeoutMs: number = 15000
  ): Promise<Response> {
    const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
    const headers: Record<string, string> = {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers as Record<string, string>),
    };

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(`/api/v1${endpoint}`, {
        ...options,
        headers,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        let errData: { code?: string; message?: string; details?: any[] } = {};
        try {
          errData = await response.json();
        } catch {
          errData = {
            code: response.status === 401 ? 'UNAUTHENTICATED' : 'HTTP_ERROR',
            message: response.statusText || 'Lỗi xử lý từ máy chủ',
          };
        }

        if (response.status === 401 && !endpoint.startsWith('/auth/login')) {
          this.setToken(null);
          this.onUnauthorized?.();
        }

        if (
          response.status === 403 &&
          errData.code === 'PASSWORD_CHANGE_REQUIRED' &&
          !endpoint.startsWith('/auth/')
        ) {
          this.onPasswordChangeRequired?.();
        }

        throw new ApiError(
          errData.code || 'HTTP_ERROR',
          errData.message || 'Lỗi xử lý từ hệ thống',
          response.status,
          errData.details || []
        );
      }

      return response;
    } catch (err: any) {
      clearTimeout(timeoutId);

      if (err instanceof ApiError) {
        throw err;
      }

      if (err.name === 'AbortError') {
        throw new ApiError(
          'REQUEST_TIMEOUT',
          `Yêu cầu kết nối quá thời gian chờ (${Math.round(timeoutMs / 1000)}s). Máy chủ không phản hồi.`,
          408
        );
      }

      // Failed to fetch: API service is offline
      throw new ApiError(
        'BACKEND_OFFLINE',
        'Không thể kết nối đến máy chủ hệ thống. Vui lòng kiểm tra kết nối hoặc dịch vụ máy chủ.',
        503
      );
    }
  }

  private static async request<T>(
    endpoint: string,
    options: RequestInit = {},
    timeoutMs: number = 15000
  ): Promise<T> {
    const response = await this.executeFetch(endpoint, options, timeoutMs);
    if (response.status === 204) {
      return undefined as unknown as T;
    }
    return (await response.json()) as T;
  }

  private static async requestBlob(
    endpoint: string,
    options: RequestInit = {},
    timeoutMs: number = 30000
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    const response = await this.executeFetch(endpoint, options, timeoutMs);
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = /filename\*?=(?:UTF-8''|")?([^";\n]+)/i.exec(disposition);
    const filename = match ? decodeURIComponent(match[1].replace(/"/g, '').trim()) : undefined;
    const rawPrintCount = response.headers.get('X-Receipt-Print-Count');
    const parsedPrintCount = rawPrintCount !== null ? Number(rawPrintCount) : NaN;
    const printCount = Number.isFinite(parsedPrintCount) ? parsedPrintCount : undefined;
    const blob = await response.blob();
    return { blob, filename, printCount };
  }

  // ==========================================
  // AUTH (US-28, US-29, US-44)
  // ==========================================

  static async login(username: string, password: string): Promise<{ token: string; user: User }> {
    const res = await this.request<{
      token: string;
      token_type: string;
      expires_in: number;
      user: User;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });

    this.setToken(res.token);
    return { token: res.token, user: res.user };
  }

  static async logout(): Promise<void> {
    try {
      await this.request<void>('/auth/logout', { method: 'POST' });
    } finally {
      this.setToken(null);
    }
  }

  static async getMe(): Promise<User> {
    return this.request<User>('/auth/me');
  }

  static async changePassword(old_password: string, new_password: string): Promise<void> {
    return this.request<void>('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ old_password, new_password }),
    });
  }

  // ==========================================
  // ROLES & USERS (US-30, US-31)
  // ==========================================

  static async getRoles(): Promise<Role[]> {
    return this.request<Role[]>('/roles');
  }

  static async getUsers(params?: {
    page?: number;
    page_size?: number;
    q?: string;
    role?: string;
    is_active?: boolean;
  }): Promise<Page<User>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.q) query.append('q', params.q);
    if (params?.role) query.append('role', params.role);
    if (params?.is_active !== undefined) query.append('is_active', String(params.is_active));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<User>>(`/users${qs}`);
  }

  static async getUser(id: number): Promise<User> {
    return this.request<User>(`/users/${id}`);
  }

  static async createUser(payload: {
    username: string;
    full_name: string;
    role_id: number;
    email?: string;
    phone?: string;
  }): Promise<UserWithTempPassword> {
    return this.request<UserWithTempPassword>('/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateUser(
    id: number,
    payload: { full_name?: string; email?: string; phone?: string; is_active?: boolean }
  ): Promise<User> {
    return this.request<User>(`/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async setUserRole(userId: number, roleId: number): Promise<User> {
    return this.request<User>(`/users/${userId}/role`, {
      method: 'PUT',
      body: JSON.stringify({ role_id: roleId }),
    });
  }

  static async lockUser(userId: number): Promise<User> {
    return this.request<User>(`/users/${userId}/lock`, {
      method: 'POST',
    });
  }

  static async unlockUser(userId: number): Promise<User> {
    return this.request<User>(`/users/${userId}/unlock`, {
      method: 'POST',
    });
  }

  static async resetUserPassword(userId: number): Promise<{ temporary_password: string }> {
    return this.request<{ temporary_password: string }>(`/users/${userId}/reset-password`, {
      method: 'POST',
    });
  }

  // ==========================================
  // APARTMENTS (US-01)
  // ==========================================

  static async getApartments(params?: {
    page?: number;
    page_size?: number;
    floor?: number;
    status?: string;
  }): Promise<Page<Apartment>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.floor !== undefined) query.append('floor', String(params.floor));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Apartment>>(`/apartments${qs}`);
  }

  static async getApartment(id: number): Promise<Apartment> {
    return this.request<Apartment>(`/apartments/${id}`);
  }

  static async createApartment(payload: {
    code: string;
    address: string;
    floor: number;
    area_m2: number;
    note?: string;
  }): Promise<Apartment> {
    return this.request<Apartment>('/apartments', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateApartment(
    id: number,
    payload: { address?: string; floor?: number; area_m2?: number; status?: string; note?: string }
  ): Promise<Apartment> {
    return this.request<Apartment>(`/apartments/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  // ==========================================
  // HOUSEHOLDS (US-01, US-02, US-03)
  // ==========================================

  static async getHouseholds(params?: {
    page?: number;
    page_size?: number;
    q?: string;
    status?: string;
  }): Promise<Page<Household>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.q) query.append('q', params.q);
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Household>>(`/households${qs}`);
  }

  static async getHousehold(id: number): Promise<Household> {
    return this.request<Household>(`/households/${id}`);
  }

  static async createHousehold(payload: {
    household_code: string;
    apartment_id: number;
    occupancy_start_date?: string;
    contact_phone: string;
    contact_email?: string;
    note?: string;
    head: {
      full_name: string;
      date_of_birth: string;
      gender: string;
      cccd?: string | null;
      no_cccd_reason?: string | null;
      permanent_address: string;
      phone?: string;
      email?: string;
      relationship_to_head: string;
      is_head?: boolean;
    };
  }): Promise<HouseholdCreated> {
    return this.request<HouseholdCreated>('/households', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateHousehold(
    id: number,
    payload: { contact_phone?: string; contact_email?: string; note?: string }
  ): Promise<Household> {
    return this.request<Household>(`/households/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async deactivateHousehold(
    id: number,
    reasonOrPayload: string | HouseholdDeactivate
  ): Promise<Household> {
    const body: HouseholdDeactivate =
      typeof reasonOrPayload === 'string' ? { reason: reasonOrPayload } : reasonOrPayload;
    return this.request<Household>(`/households/${id}/deactivate`, {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  static async transferHousehold(
    id: number,
    payload: HouseholdTransferRequest
  ): Promise<HouseholdCreated> {
    return this.request<HouseholdCreated>(`/households/${id}/transfer`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async changeHead(
    id: number,
    payload: {
      new_head_resident_id: number;
      effective_date: string;
      reason?: string;
      member_relationship_updates?: HeadMemberRelationUpdate[];
    }
  ): Promise<Household> {
    return this.request<Household>(`/households/${id}/head`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  }

  // ==========================================
  // FEE TYPES (US-12, US-13)
  // ==========================================

  static async getFeeTypes(params?: {
    page?: number;
    page_size?: number;
    status?: string;
    fee_group?: string;
  }): Promise<Page<FeeType>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);
    if (params?.fee_group) query.append('fee_group', params.fee_group);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<FeeType>>(`/fee-types${qs}`);
  }

  static async createFeeType(payload: {
    code: string;
    name: string;
    fee_group: string;
    calc_method: string;
    unit_label: string;
    vehicle_type?: string;
    is_mandatory?: boolean;
    is_pass_through?: boolean;
    provider_id?: number;
    cycle?: string;
    due_day?: number;
    description?: string;
  }): Promise<FeeType> {
    return this.request<FeeType>('/fee-types', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateFeeType(
    id: number,
    payload: {
      code?: string;
      name?: string;
      calc_method?: string;
      unit_label?: string;
      provider_id?: number | null;
      cycle?: string;
      due_day?: number;
      description?: string;
    }
  ): Promise<FeeType> {
    return this.request<FeeType>(`/fee-types/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async deactivateFeeType(id: number): Promise<FeeType> {
    return this.request<FeeType>(`/fee-types/${id}/deactivate`, {
      method: 'POST',
    });
  }

  static async getFeeType(id: number): Promise<FeeType> {
    return this.request<FeeType>(`/fee-types/${id}`);
  }

  static async getFeeRates(feeTypeId: number): Promise<FeeRate[]> {
    return this.request<FeeRate[]>(`/fee-types/${feeTypeId}/rates`);
  }

  static async createFeeRate(
    feeTypeId: number,
    payload: {
      unit_price?: number | null;
      tier_rates?: FeeTierRate[] | null;
      effective_from: string;
    }
  ): Promise<FeeRate> {
    return this.request<FeeRate>(`/fee-types/${feeTypeId}/rates`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  // ==========================================
  // FEE EXEMPTIONS (US-15, US-16)
  // ==========================================

  static async getFeeExemptions(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    fee_type_id?: number;
    billing_period_id?: number;
    status?: string;
  }): Promise<FeeExemptionPage> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.fee_type_id) query.append('fee_type_id', String(params.fee_type_id));
    if (params?.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<FeeExemptionPage>(`/fee-exemptions${qs}`);
  }

  static async createFeeExemption(payload: {
    household_id: number;
    fee_type_id: number;
    discount_type: DiscountType;
    discount_value: number;
    reason: string;
    decision_no: string;
    valid_from: string;
    valid_to?: string | null;
  }): Promise<FeeExemption> {
    return this.request<FeeExemption>('/fee-exemptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async approveFeeExemption(id: number): Promise<FeeExemption> {
    return this.request<FeeExemption>(`/fee-exemptions/${id}/approve`, {
      method: 'POST',
    });
  }

  static async revokeFeeExemption(id: number, reason: string): Promise<FeeExemption> {
    return this.request<FeeExemption>(`/fee-exemptions/${id}/revoke`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  // ==========================================
  // RESIDENTS (US-05, US-06)
  // ==========================================

  static async getHouseholdResidents(
    householdId: number,
    params?: {
      page?: number;
      page_size?: number;
      residence_status?: string;
      include_deleted?: boolean;
    }
  ): Promise<Page<Resident>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.residence_status) query.append('residence_status', params.residence_status);
    if (params?.include_deleted !== undefined) {
      query.append('include_deleted', String(params.include_deleted));
    }

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Resident>>(`/households/${householdId}/residents${qs}`);
  }

  static async createResident(
    householdId: number,
    payload: {
      full_name: string;
      date_of_birth: string;
      gender: string;
      cccd?: string | null;
      no_cccd_reason?: string | null;
      permanent_address?: string;
      phone?: string;
      email?: string;
      relationship_to_head?: string;
      is_head?: boolean;
      arrival_event?: {
        event_type: ResidencyEventCreateType;
        effective_date: string;
        reason: string;
      };
    }
  ): Promise<Resident> {
    return this.request<Resident>(`/households/${householdId}/residents`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async getResident(residentId: number): Promise<Resident> {
    return this.request<Resident>(`/residents/${residentId}`);
  }

  static async updateResident(
    residentId: number,
    payload: {
      full_name?: string;
      date_of_birth?: string;
      gender?: string;
      cccd?: string | null;
      no_cccd_reason?: string | null;
      permanent_address?: string;
      phone?: string;
      email?: string;
      relationship_to_head?: string;
    }
  ): Promise<Resident> {
    return this.request<Resident>(`/residents/${residentId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async deleteResident(residentId: number, reason?: string): Promise<void> {
    const qs = reason ? `?reason=${encodeURIComponent(reason)}` : '';
    return this.request<void>(`/residents/${residentId}${qs}`, {
      method: 'DELETE',
    });
  }

  // ==========================================
  // IMPORT EXCEL (US-04)
  // ==========================================

  static async previewImportExcel(file: File): Promise<ImportPreviewResult> {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<ImportPreviewResult>(
      '/import/excel/preview',
      {
        method: 'POST',
        body: formData,
      },
      30000
    );
  }

  static async importExcel(file: File): Promise<ImportResult> {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<ImportResult>(
      '/import/excel',
      {
        method: 'POST',
        body: formData,
      },
      30000
    );
  }

  // ==========================================
  // VEHICLES (US-36)
  // ==========================================

  static async getVehicles(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    plate_number?: string;
    vehicle_type?: string;
    status?: string;
  }): Promise<Page<Vehicle>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.plate_number) query.append('plate_number', params.plate_number);
    if (params?.vehicle_type) query.append('vehicle_type', params.vehicle_type);
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Vehicle>>(`/vehicles${qs}`);
  }

  static async createVehicle(payload: {
    household_id: number;
    plate_number?: string | null;
    vehicle_type: VehicleType;
    brand?: string | null;
    color?: string | null;
    registered_date?: string;
  }): Promise<Vehicle> {
    return this.request<Vehicle>('/vehicles', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateVehicle(
    id: number,
    payload: {
      plate_number?: string | null;
      vehicle_type?: VehicleType;
      brand?: string | null;
      color?: string | null;
    }
  ): Promise<Vehicle> {
    return this.request<Vehicle>(`/vehicles/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async unregisterVehicle(
    id: number,
    payload?: { unregistered_date?: string }
  ): Promise<Vehicle> {
    return this.request<Vehicle>(`/vehicles/${id}/unregister`, {
      method: 'POST',
      body: payload ? JSON.stringify(payload) : undefined,
    });
  }

  // ==========================================
  // BILLING, UTILITY READINGS & INVOICES (US-17, US-37, US-38, US-47)
  // ==========================================

  static async getBillingPeriods(params?: {
    page?: number;
    page_size?: number;
    status?: string;
    year?: number;
  }): Promise<Page<BillingPeriod>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);
    if (params?.year) query.append('year', String(params.year));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<BillingPeriod>>(`/billing-periods${qs}`);
  }

  static async createBillingPeriod(payload: {
    period_month: string;
    name: string;
    due_date: string;
    cycle?: string;
  }): Promise<BillingPeriod> {
    return this.request<BillingPeriod>('/billing-periods', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async getBillingPeriod(id: number): Promise<BillingPeriod> {
    return this.request<BillingPeriod>(`/billing-periods/${id}`);
  }

  static async generateBillingInvoices(id: number): Promise<GenerateResult> {
    return this.request<GenerateResult>(
      `/billing-periods/${id}/generate`,
      {
        method: 'POST',
      },
      30000
    );
  }

  static async closeBillingPeriod(id: number): Promise<BillingPeriod> {
    return this.request<BillingPeriod>(`/billing-periods/${id}/close`, {
      method: 'POST',
    });
  }

  static async exportBillingPeriodNotices(
    id: number,
    format: 'pdf' | 'xlsx' = 'pdf'
  ): Promise<{ blob: Blob; filename?: string }> {
    const accept =
      format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/billing-periods/${id}/notices?format=${format}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  static async getInvoices(params?: {
    page?: number;
    page_size?: number;
    billing_period_id?: number;
    household_id?: number;
    status?: string;
  }): Promise<Page<Invoice>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_period_id) query.append('billing_period_id', String(params.billing_period_id));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Invoice>>(`/invoices${qs}`);
  }

  static async getInvoice(id: number): Promise<InvoiceDetail> {
    return this.request<InvoiceDetail>(`/invoices/${id}`);
  }

  static async downloadInvoiceNoticePdf(id: number): Promise<{ blob: Blob; filename?: string }> {
    return this.requestBlob(`/invoices/${id}/notice`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }

  // ==========================================
  // UTILITIES PASS-THROUGH — METHOD A (US-38, US-39)
  // ==========================================

  static async getUtilityReadings(params?: {
    page?: number;
    page_size?: number;
    billing_month?: string;
    provider_id?: number;
    fee_type_id?: number;
    household_id?: number;
  }): Promise<Page<UtilityReading>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.fee_type_id) query.append('fee_type_id', String(params.fee_type_id));
    if (params?.household_id) query.append('household_id', String(params.household_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityReading>>(`/utility-readings${qs}`);
  }

  static async createUtilityReading(payload: {
    household_id: number;
    fee_type_id: number;
    billing_month: string;
    previous_index: number;
    current_index: number;
    unit_price?: number | null;
  }): Promise<UtilityReading> {
    return this.request<UtilityReading>('/utility-readings', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateUtilityReading(
    id: number,
    payload: {
      previous_index?: number;
      current_index?: number;
      unit_price?: number | null;
    }
  ): Promise<UtilityReading> {
    return this.request<UtilityReading>(`/utility-readings/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async getUtilitySubscriptions(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    provider_id?: number;
    status?: string;
  }): Promise<Page<UtilitySubscription>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilitySubscription>>(`/utility-subscriptions${qs}`);
  }

  static async createUtilitySubscription(payload: {
    household_id: number;
    provider_id: number;
    fee_type_id: number;
    package_name?: string;
    monthly_fee?: number | null;
    effective_from: string;
  }): Promise<UtilitySubscription> {
    return this.request<UtilitySubscription>('/utility-subscriptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async deactivateUtilitySubscription(id: number): Promise<UtilitySubscription> {
    return this.request<UtilitySubscription>(`/utility-subscriptions/${id}/deactivate`, {
      method: 'POST',
    });
  }

  static async getUtilityBills(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    provider_id?: number;
    billing_month?: string;
    status?: string;
  }): Promise<Page<UtilityBill>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityBill>>(`/utility-bills${qs}`);
  }

  static async generateUtilityBills(payload: {
    billing_month: string;
    provider_id?: number;
    due_date?: string;
  }): Promise<UtilityBillGenerateResult> {
    return this.request<UtilityBillGenerateResult>(
      '/utility-bills/generate',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      30000
    );
  }

  static async getUtilityBill(id: number): Promise<UtilityBill> {
    return this.request<UtilityBill>(`/utility-bills/${id}`);
  }

  static async getUtilityPayments(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    provider_id?: number;
    billing_month?: string;
    status?: string;
  }): Promise<Page<UtilityPayment>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityPayment>>(`/utility-payments${qs}`);
  }

  static async createUtilityPayment(
    payload: {
      household_id: number;
      provider_id: number;
      amount: number;
      method: PaymentMethod;
      reference_no?: string;
      note?: string;
      paid_at?: string;
      allocations: UtilityPaymentAllocation[];
    },
    idempotencyKey: string
  ): Promise<UtilityPayment> {
    return this.request<UtilityPayment>('/utility-payments', {
      method: 'POST',
      headers: {
        'Idempotency-Key': idempotencyKey,
      },
      body: JSON.stringify(payload),
    });
  }

  static async cancelUtilityPayment(id: number, cancel_reason: string): Promise<UtilityPayment> {
    return this.request<UtilityPayment>(`/utility-payments/${id}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ cancel_reason }),
    });
  }

  static async downloadUtilityPaymentReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/utility-payments/${id}/receipt`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }

  // ==========================================
  // GLOBAL SEARCH / OMNIBOX (US-23)
  // ==========================================

  static async globalSearch(q: string, limit: number = 10): Promise<SearchResult> {
    const query = new URLSearchParams();
    query.append('q', q);
    query.append('limit', String(limit));
    return this.request<SearchResult>(`/search?${query.toString()}`);
  }

  // ==========================================
  // AUDIT LOGS (US-32)
  // ==========================================

  static async getAuditLogs(params?: {
    page?: number;
    page_size?: number;
    action?: string;
    entity_type?: string;
    from?: string;
    to?: string;
    user_id?: number;
  }): Promise<Page<AuditLog>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.action) query.append('action', params.action);
    if (params?.entity_type) query.append('entity_type', params.entity_type);
    if (params?.from) query.append('from', params.from);
    if (params?.to) query.append('to', params.to);
    if (params?.user_id) query.append('user_id', String(params.user_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<AuditLog>>(`/audit-logs${qs}`);
  }

  // ==========================================
  // SYSTEM BACKUPS & RESTORE PA B (US-45)
  // ==========================================

  static async getBackupJobs(params?: {
    page?: number;
    page_size?: number;
    status?: string;
  }): Promise<Page<BackupJob>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<BackupJob>>(`/system/backups${qs}`);
  }

  static async getBackupJob(id: number): Promise<BackupJob> {
    return this.request<BackupJob>(`/system/backups/${id}`);
  }

  static async triggerBackup(): Promise<BackupJob> {
    return this.request<BackupJob>('/system/backups', {
      method: 'POST',
    });
  }

  static async getBackupPolicy(): Promise<BackupPolicy> {
    return this.request<BackupPolicy>('/system/backup-policy');
  }

  static async updateBackupPolicy(payload: BackupPolicyUpdate): Promise<BackupPolicy> {
    return this.request<BackupPolicy>('/system/backup-policy', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async restoreBackup(id: number): Promise<BackupJob> {
    return this.request<BackupJob>(`/system/backups/${id}/restore`, {
      method: 'POST',
    });
  }

  // ==========================================
  // SPRINT 3: RESIDENCY EVENTS, TEMPORARY STAYS & POLICE REPORT (US-07..11)
  // ==========================================

  static async getHouseholdEvents(
    householdId: number,
    params?: { page?: number; page_size?: number }
  ): Promise<Page<ResidencyEvent>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ResidencyEvent>>(`/households/${householdId}/events${qs}`);
  }

  static async getResidentEvents(
    residentId: number,
    params?: { page?: number; page_size?: number }
  ): Promise<Page<ResidencyEvent>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ResidencyEvent>>(`/residents/${residentId}/events${qs}`);
  }

  static async createResidentEvent(
    residentId: number,
    payload: {
      event_type: ResidencyEventCreateType;
      effective_date: string;
      reason: string;
    }
  ): Promise<ResidencyEvent> {
    return this.request<ResidencyEvent>(`/residents/${residentId}/events`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async getTemporaryStays(params?: {
    page?: number;
    page_size?: number;
    status?: string;
    household_id?: number;
  }): Promise<Page<TemporaryStay>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);
    if (params?.household_id) query.append('household_id', String(params.household_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<TemporaryStay>>(`/temporary-stays${qs}`);
  }

  static async createTemporaryStay(payload: {
    household_id: number;
    apartment_id: number;
    full_name: string;
    date_of_birth: string;
    gender: Gender;
    cccd?: string | null;
    no_cccd_reason?: string | null;
    phone?: string;
    permanent_address: string;
    start_date: string;
    end_date: string;
    note?: string;
  }): Promise<TemporaryStay> {
    return this.request<TemporaryStay>('/temporary-stays', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateTemporaryStay(
    id: number,
    payload: {
      end_date?: string;
      phone?: string | null;
      permanent_address?: string;
      note?: string | null;
    }
  ): Promise<TemporaryStay> {
    return this.request<TemporaryStay>(`/temporary-stays/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async getExpiringStays(): Promise<ExpiringStay[]> {
    return this.request<ExpiringStay[]>('/temporary-stays/expiring');
  }

  static async endTemporaryStay(id: number): Promise<TemporaryStay> {
    return this.request<TemporaryStay>(`/temporary-stays/${id}/end`, {
      method: 'POST',
    });
  }

  static async getTemporaryAbsences(params?: {
    page?: number;
    page_size?: number;
    status?: string;
    resident_id?: number;
  }): Promise<Page<TemporaryAbsence>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);
    if (params?.resident_id) query.append('resident_id', String(params.resident_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<TemporaryAbsence>>(`/temporary-absences${qs}`);
  }

  static async createTemporaryAbsence(payload: {
    resident_id: number;
    start_date: string;
    end_date: string;
    destination: string;
    reason: string;
  }): Promise<TemporaryAbsence> {
    return this.request<TemporaryAbsence>('/temporary-absences', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async updateTemporaryAbsence(
    id: number,
    payload: {
      end_date?: string;
      destination?: string;
      reason?: string;
    }
  ): Promise<TemporaryAbsence> {
    return this.request<TemporaryAbsence>(`/temporary-absences/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  static async returnTemporaryAbsence(
    id: number,
    returned_date: string
  ): Promise<TemporaryAbsence> {
    return this.request<TemporaryAbsence>(`/temporary-absences/${id}/return`, {
      method: 'POST',
      body: JSON.stringify({ returned_date }),
    });
  }

  static async getResidencyReport(params: { from: string; to: string }): Promise<ResidencyReport> {
    const query = new URLSearchParams({
      from: params.from,
      to: params.to,
      format: 'json',
    });
    return this.request<ResidencyReport>(`/reports/residency?${query.toString()}`);
  }

  static async downloadResidencyReport(params: {
    from: string;
    to: string;
    format: 'xlsx' | 'pdf';
  }): Promise<{ blob: Blob; filename?: string }> {
    const query = new URLSearchParams({
      from: params.from,
      to: params.to,
      format: params.format,
    });
    const accept =
      params.format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/reports/residency?${query.toString()}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  // ==========================================
  // SPRINT 3: PORTAL & CHANGE REQUESTS (US-33, US-34, US-40, US-41)
  // ==========================================

  static async getPortalHousehold(): Promise<PortalHousehold> {
    return this.request<PortalHousehold>('/portal/household');
  }

  static async uploadPortalEvidence(file: File): Promise<EvidenceUploadResult> {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<EvidenceUploadResult>(
      '/portal/change-requests/evidence',
      {
        method: 'POST',
        body: formData,
      },
      30000
    );
  }

  static async getPortalChangeRequests(params?: {
    page?: number;
    page_size?: number;
  }): Promise<Page<ChangeRequest>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ChangeRequest>>(`/portal/change-requests${qs}`);
  }

  static async createPortalChangeRequest(payload: {
    request_type: ChangeRequestType;
    resident_id?: number;
    proposed_data: Record<string, any>;
    evidence_files?: string[];
  }): Promise<ChangeRequest> {
    return this.request<ChangeRequest>('/portal/change-requests', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async getPortalDonationCampaigns(params?: {
    page?: number;
    page_size?: number;
  }): Promise<Page<DonationCampaign>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<DonationCampaign>>(`/portal/donation-campaigns${qs}`);
  }

  static async getPortalDonations(params?: {
    page?: number;
    page_size?: number;
    campaign_id?: number;
  }): Promise<Page<Donation>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.campaign_id) query.append('campaign_id', String(params.campaign_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Donation>>(`/portal/donations${qs}`);
  }

  static async downloadPortalDonationReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/portal/donations/${id}/receipt`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }

  static async getChangeRequests(params?: {
    page?: number;
    page_size?: number;
    status?: string;
  }): Promise<Page<ChangeRequest>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ChangeRequest>>(`/change-requests${qs}`);
  }

  static async approveChangeRequest(id: number): Promise<ChangeRequest> {
    return this.request<ChangeRequest>(`/change-requests/${id}/approve`, {
      method: 'PUT',
    });
  }

  static async rejectChangeRequest(id: number, reject_reason: string): Promise<ChangeRequest> {
    return this.request<ChangeRequest>(`/change-requests/${id}/reject`, {
      method: 'PUT',
      body: JSON.stringify({ reject_reason }),
    });
  }

  // ==========================================
  // SPRINT 3: SERVICE PROVIDERS & SETTLEMENTS (US-39)
  // ==========================================

  static async getServiceProviders(params?: {
    page?: number;
    page_size?: number;
  }): Promise<Page<ServiceProvider>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ServiceProvider>>(`/service-providers${qs}`);
  }

  static async createServiceProvider(payload: {
    name: string;
    service_type: ServiceType;
    contact?: string;
  }): Promise<ServiceProvider> {
    return this.request<ServiceProvider>('/service-providers', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async getProviderSettlements(params?: {
    page?: number;
    page_size?: number;
    provider_id?: number;
    billing_month?: string;
    status?: string;
  }): Promise<Page<ProviderSettlement>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ProviderSettlement>>(`/provider-settlements${qs}`);
  }

  static async createProviderSettlement(payload: {
    provider_id: number;
    billing_month: string;
  }): Promise<ProviderSettlement> {
    return this.request<ProviderSettlement>('/provider-settlements', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async downloadProviderSettlements(params: {
    format: 'xlsx' | 'pdf';
    provider_id?: number;
    billing_month?: string;
    status?: string;
  }): Promise<{ blob: Blob; filename?: string }> {
    const query = new URLSearchParams();
    query.append('format', params.format);
    if (params.provider_id) query.append('provider_id', String(params.provider_id));
    if (params.billing_month) query.append('billing_month', params.billing_month);
    if (params.status) query.append('status', params.status);

    const accept =
      params.format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/provider-settlements?${query.toString()}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  static async reconcileProviderSettlement(
    id: number,
    payload: {
      amount_remitted: number;
      remitted_date: string;
      note?: string;
    }
  ): Promise<ProviderSettlement> {
    return this.request<ProviderSettlement>(`/provider-settlements/${id}/reconcile`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  // ==========================================
  // SPRINT 3: CASHIER, PAYMENTS, CREDIT & DEBT (US-18..22)
  // ==========================================

  static async getHouseholdCredit(householdId: number): Promise<HouseholdCredit> {
    return this.request<HouseholdCredit>(`/households/${householdId}/credit`);
  }

  static async cashierSearch(q: string): Promise<CashierHousehold[]> {
    const query = new URLSearchParams();
    query.append('q', q);
    return this.request<CashierHousehold[]>(`/cashier/search?${query.toString()}`);
  }

  static async getPayments(params?: {
    page?: number;
    page_size?: number;
    household_id?: number;
    status?: string;
    from?: string;
    to?: string;
  }): Promise<Page<Payment>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.status) query.append('status', params.status);
    if (params?.from) query.append('from', params.from);
    if (params?.to) query.append('to', params.to);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Payment>>(`/payments${qs}`);
  }

  static async createPayment(
    payload: {
      household_id: number;
      amount: number;
      method: PaymentMethod;
      reference_no?: string;
      note?: string;
      allocations?: PaymentAllocation[];
      confirm_overpayment?: boolean;
      paid_at?: string;
    },
    idempotencyKey: string
  ): Promise<Payment> {
    return this.request<Payment>('/payments', {
      method: 'POST',
      headers: {
        'Idempotency-Key': idempotencyKey,
      },
      body: JSON.stringify(payload),
    });
  }

  static async getPayment(id: number): Promise<Payment> {
    return this.request<Payment>(`/payments/${id}`);
  }

  static async cancelPayment(id: number, cancel_reason: string): Promise<Payment> {
    return this.request<Payment>(`/payments/${id}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ cancel_reason }),
    });
  }

  static async downloadPaymentReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/payments/${id}/receipt`, {
      method: 'GET',
      headers: {
        Accept: 'application/pdf',
      },
    });
  }

  static async getDebtReport(params?: {
    billing_period_id?: number;
    fee_type_id?: number;
    overdue_only?: boolean;
    status?: DebtStatus | string;
  }): Promise<DebtReport> {
    const query = new URLSearchParams();
    query.append('format', 'json');
    if (params?.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    if (params?.fee_type_id) {
      query.append('fee_type_id', String(params.fee_type_id));
    }
    if (params?.overdue_only) {
      query.append('overdue_only', 'true');
    }
    if (params?.status) {
      query.append('status', params.status);
    }
    return this.request<DebtReport>(`/reports/debt?${query.toString()}`);
  }

  static async downloadDebtReport(params: {
    format: 'xlsx' | 'pdf';
    billing_period_id?: number;
    fee_type_id?: number;
    overdue_only?: boolean;
    status?: DebtStatus | string;
  }): Promise<{ blob: Blob; filename?: string }> {
    const query = new URLSearchParams();
    query.append('format', params.format);
    if (params.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    if (params.fee_type_id) {
      query.append('fee_type_id', String(params.fee_type_id));
    }
    if (params.overdue_only) {
      query.append('overdue_only', 'true');
    }
    if (params.status) {
      query.append('status', params.status);
    }
    const accept =
      params.format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/reports/debt?${query.toString()}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  // ==========================================
  // SPRINT 3: DONATION CAMPAIGNS & DONATIONS (US-40, US-41)
  // ==========================================

  static async getDonationCampaigns(params?: {
    page?: number;
    page_size?: number;
    status?: string;
  }): Promise<Page<DonationCampaign>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<DonationCampaign>>(`/donation-campaigns${qs}`);
  }

  static async createDonationCampaign(payload: {
    code: string;
    name: string;
    description?: string;
    start_date: string;
    end_date: string;
  }): Promise<DonationCampaign> {
    return this.request<DonationCampaign>('/donation-campaigns', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async closeDonationCampaign(id: number): Promise<DonationCampaign> {
    return this.request<DonationCampaign>(`/donation-campaigns/${id}/close`, {
      method: 'POST',
    });
  }

  static async getDonations(params?: {
    page?: number;
    page_size?: number;
    campaign_id?: number;
    household_id?: number;
    status?: string;
  }): Promise<Page<Donation>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.campaign_id) query.append('campaign_id', String(params.campaign_id));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Donation>>(`/donations${qs}`);
  }

  static async createDonation(
    payload: {
      campaign_id: number;
      household_id: number;
      amount: number;
      method: PaymentMethod;
      reference_no?: string;
      donated_at?: string;
      note?: string;
    },
    idempotencyKey: string
  ): Promise<Donation> {
    return this.request<Donation>('/donations', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify(payload),
    });
  }

  static async cancelDonation(id: number, cancel_reason: string): Promise<Donation> {
    return this.request<Donation>(`/donations/${id}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ cancel_reason }),
    });
  }

  static async downloadDonationReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/donations/${id}/receipt`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }

  // ==========================================
  // SPRINT 4: DASHBOARD & EXECUTIVE REPORTS (US-24..27, US-42, US-43)
  // ==========================================

  static async getDashboard(billingPeriodId?: number): Promise<Dashboard> {
    const query = new URLSearchParams();
    if (billingPeriodId) {
      query.append('billing_period_id', String(billingPeriodId));
    }
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Dashboard>(`/dashboard${qs}`);
  }

  static async getRevenueReport(params?: {
    from?: string;
    to?: string;
    group_by?: RevenueGroupBy;
    billing_period_id?: number;
  }): Promise<RevenueReport> {
    const query = new URLSearchParams();
    query.append('format', 'json');
    if (params?.from) query.append('from', params.from);
    if (params?.to) query.append('to', params.to);
    if (params?.group_by) query.append('group_by', params.group_by);
    if (params?.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    return this.request<RevenueReport>(`/reports/revenue?${query.toString()}`);
  }

  static async downloadRevenueReport(params: {
    format: 'xlsx' | 'pdf';
    from?: string;
    to?: string;
    group_by?: RevenueGroupBy;
    billing_period_id?: number;
  }): Promise<{ blob: Blob; filename?: string }> {
    const query = new URLSearchParams();
    query.append('format', params.format);
    if (params.from) query.append('from', params.from);
    if (params.to) query.append('to', params.to);
    if (params.group_by) query.append('group_by', params.group_by);
    if (params.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    const accept =
      params.format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/reports/revenue?${query.toString()}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  static async getDemographicsReport(): Promise<DemographicsReport> {
    return this.request<DemographicsReport>('/reports/demographics?format=json');
  }

  static async downloadDemographicsReport(
    format: 'xlsx' | 'pdf'
  ): Promise<{ blob: Blob; filename?: string }> {
    const accept =
      format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/reports/demographics?format=${format}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  static async getDonationSettlements(params?: {
    campaign_id?: number;
    from?: string;
    to?: string;
  }): Promise<DonationSettlementReport> {
    const query = new URLSearchParams();
    query.append('format', 'json');
    if (params?.campaign_id) query.append('campaign_id', String(params.campaign_id));
    if (params?.from) query.append('from', params.from);
    if (params?.to) query.append('to', params.to);
    return this.request<DonationSettlementReport>(
      `/reports/donation-settlements?${query.toString()}`
    );
  }

  static async downloadDonationSettlements(params: {
    format: 'xlsx' | 'pdf';
    campaign_id?: number;
    from?: string;
    to?: string;
  }): Promise<{ blob: Blob; filename?: string }> {
    const query = new URLSearchParams();
    query.append('format', params.format);
    if (params.campaign_id) query.append('campaign_id', String(params.campaign_id));
    if (params.from) query.append('from', params.from);
    if (params.to) query.append('to', params.to);
    const accept =
      params.format === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf';
    return this.requestBlob(
      `/reports/donation-settlements?${query.toString()}`,
      {
        method: 'GET',
        headers: { Accept: accept },
      },
      30000
    );
  }

  // ==========================================
  // SPRINT 4: RESIDENT PORTAL FINANCE & UTILITIES (US-35, US-47)
  // ==========================================

  static async getPortalInvoices(params?: {
    page?: number;
    page_size?: number;
  }): Promise<PortalInvoicePage> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<PortalInvoicePage>(`/portal/invoices${qs}`);
  }

  static async getPortalInvoiceDetail(id: number): Promise<InvoiceDetail> {
    return this.request<InvoiceDetail>(`/portal/invoices/${id}`);
  }

  static async downloadPortalInvoiceNotice(
    id: number
  ): Promise<{ blob: Blob; filename?: string }> {
    return this.requestBlob(
      `/portal/invoices/${id}/notice`,
      {
        method: 'GET',
        headers: { Accept: 'application/pdf' },
      },
      30000
    );
  }

  static async getPortalPayments(params?: {
    page?: number;
    page_size?: number;
  }): Promise<Page<Payment>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<Payment>>(`/portal/payments${qs}`);
  }

  static async downloadPortalPaymentReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/portal/payments/${id}/receipt`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }

  static async getPortalUtilityReadings(params?: {
    page?: number;
    page_size?: number;
    billing_month?: string;
  }): Promise<Page<UtilityReading>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityReading>>(`/portal/utility-readings${qs}`);
  }

  static async getPortalUtilityBills(params?: {
    page?: number;
    page_size?: number;
    billing_month?: string;
    status?: string;
  }): Promise<Page<UtilityBill>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    if (params?.status) query.append('status', params.status);
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityBill>>(`/portal/utility-bills${qs}`);
  }

  static async getPortalUtilityPayments(params?: {
    page?: number;
    page_size?: number;
    billing_month?: string;
  }): Promise<Page<UtilityPayment>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_month) query.append('billing_month', params.billing_month);
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityPayment>>(`/portal/utility-payments${qs}`);
  }

  static async downloadPortalUtilityPaymentReceipt(
    id: number
  ): Promise<{ blob: Blob; filename?: string; printCount?: number }> {
    return this.requestBlob(`/portal/utility-payments/${id}/receipt`, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
    });
  }
}
