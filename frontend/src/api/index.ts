import {
  Apartment,
  AuditLog,
  BackupJob,
  BillingPeriod,
  CashierHousehold,
  ChangeRequest,
  ChangeRequestType,
  DebtReport,
  DiscountType,
  Donation,
  DonationCampaign,
  ExpiringStay,
  FeeExemption,
  FeeRate,
  FeeType,
  Gender,
  GenerateResult,
  Household,
  HouseholdCreated,
  HouseholdCredit,
  ImportResult,
  Invoice,
  InvoiceDetail,
  Page,
  Payment,
  PaymentAllocation,
  PaymentMethod,
  PortalHousehold,
  ProviderSettlement,
  ResidencyEvent,
  ResidencyEventCreateType,
  Resident,
  Role,
  SearchResult,
  ServiceProvider,
  ServiceType,
  TemporaryAbsence,
  TemporaryStay,
  User,
  UserWithTempPassword,
  UtilityReading,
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

  static setOnUnauthorized(cb: (() => void) | null) {
    this.onUnauthorized = cb;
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
    timeoutMs: number = 8000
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
          'Yêu cầu kết nối quá thời gian chờ (8s). Máy chủ không phản hồi.',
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
    timeoutMs: number = 8000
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
    timeoutMs: number = 15000
  ): Promise<{ blob: Blob; filename?: string }> {
    const response = await this.executeFetch(endpoint, options, timeoutMs);
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = /filename\*?=(?:UTF-8''|")?([^";\n]+)/i.exec(disposition);
    const filename = match ? decodeURIComponent(match[1].replace(/"/g, '').trim()) : undefined;
    const blob = await response.blob();
    return { blob, filename };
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
    payload: { floor?: number; area_m2?: number; status?: string; note?: string }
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
    apartment_id?: number;
    occupancy_start_date?: string;
    contact_phone?: string;
    contact_email?: string;
    note?: string;
    head?: {
      full_name: string;
      date_of_birth: string;
      gender: string;
      cccd?: string;
      phone?: string;
      email?: string;
      relationship_to_head?: string;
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

  static async deactivateHousehold(id: number, reason: string): Promise<Household> {
    return this.request<Household>(`/households/${id}/deactivate`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  static async transferApartment(
    id: number,
    payload: { new_household_id: number; effective_date: string; reason?: string }
  ): Promise<Household> {
    return this.request<Household>(`/households/${id}/transfer`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async changeHead(
    id: number,
    payload: { new_head_resident_id: number; effective_date: string; reason?: string }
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
      name?: string;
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
    payload: { unit_price: number; effective_from: string }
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
    status?: string;
  }): Promise<Page<FeeExemption>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.household_id) query.append('household_id', String(params.household_id));
    if (params?.fee_type_id) query.append('fee_type_id', String(params.fee_type_id));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<FeeExemption>>(`/fee-exemptions${qs}`);
  }

  static async createFeeExemption(payload: {
    household_id: number;
    fee_type_id: number;
    discount_type: DiscountType;
    discount_value: number;
    reason: string;
    decision_no?: string;
    valid_from: string;
    valid_to?: string;
  }): Promise<FeeExemption> {
    return this.request<FeeExemption>('/fee-exemptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async revokeFeeExemption(id: number): Promise<FeeExemption> {
    return this.request<FeeExemption>(`/fee-exemptions/${id}/revoke`, {
      method: 'POST',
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
      cccd?: string;
      phone?: string;
      email?: string;
      relationship_to_head?: string;
      is_head?: boolean;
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
      cccd?: string;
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
    plate_number: string;
    vehicle_type: VehicleType;
    brand?: string;
    color?: string;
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
      plate_number?: string;
      vehicle_type?: VehicleType;
      brand?: string;
      color?: string;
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
    due_date?: string;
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

  static async getUtilityReadings(params?: {
    page?: number;
    page_size?: number;
    billing_period_id?: number;
    fee_type_id?: number;
    household_id?: number;
  }): Promise<Page<UtilityReading>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.billing_period_id) query.append('billing_period_id', String(params.billing_period_id));
    if (params?.fee_type_id) query.append('fee_type_id', String(params.fee_type_id));
    if (params?.household_id) query.append('household_id', String(params.household_id));

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<UtilityReading>>(`/utility-readings${qs}`);
  }

  static async createUtilityReading(payload: {
    household_id: number;
    fee_type_id: number;
    billing_period_id: number;
    previous_index: number;
    current_index: number;
    unit_price?: number;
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
      unit_price?: number;
    }
  ): Promise<UtilityReading> {
    return this.request<UtilityReading>(`/utility-readings/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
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
  // SYSTEM BACKUPS (US-45)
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

  static async triggerBackup(): Promise<BackupJob> {
    return this.request<BackupJob>('/system/backups', {
      method: 'POST',
    });
  }

  // ==========================================
  // SPRINT 3: RESIDENCY EVENTS & TEMPORARY STAYS (US-07, US-08, US-09, US-10, US-11)
  // ==========================================

  static async getResidentEvents(residentId: number): Promise<ResidencyEvent[]> {
    return this.request<ResidencyEvent[]>(`/residents/${residentId}/events`);
  }

  static async createResidentEvent(
    residentId: number,
    payload: {
      event_type: ResidencyEventCreateType;
      effective_date: string;
      reason?: string;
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
    date_of_birth?: string;
    gender?: Gender | string;
    cccd: string;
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
    destination?: string;
    reason?: string;
  }): Promise<TemporaryAbsence> {
    return this.request<TemporaryAbsence>('/temporary-absences', {
      method: 'POST',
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

  // ==========================================
  // SPRINT 3: PORTAL & CHANGE REQUESTS (US-33, US-34, US-40)
  // ==========================================

  static async getPortalHousehold(): Promise<PortalHousehold> {
    return this.request<PortalHousehold>('/portal/household');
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
    billing_period_id?: number;
    status?: string;
  }): Promise<Page<ProviderSettlement>> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.provider_id) query.append('provider_id', String(params.provider_id));
    if (params?.billing_period_id) query.append('billing_period_id', String(params.billing_period_id));
    if (params?.status) query.append('status', params.status);

    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<Page<ProviderSettlement>>(`/provider-settlements${qs}`);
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
  // SPRINT 3: CASHIER, PAYMENTS, CREDIT & DEBT (US-18, US-19, US-20, US-21, US-22)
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

  static async downloadPaymentReceipt(id: number): Promise<{ blob: Blob; filename?: string }> {
    return this.requestBlob(`/payments/${id}/receipt`, {
      method: 'GET',
      headers: {
        Accept: 'application/pdf',
      },
    });
  }

  static async getDebtReport(params?: { billing_period_id?: number }): Promise<DebtReport> {
    const query = new URLSearchParams();
    query.append('format', 'json');
    if (params?.billing_period_id) {
      query.append('billing_period_id', String(params.billing_period_id));
    }
    return this.request<DebtReport>(`/reports/debt?${query.toString()}`);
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
    end_date?: string;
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

  static async createDonation(payload: {
    campaign_id: number;
    household_id: number;
    amount: number;
    method: PaymentMethod;
    note?: string;
  }): Promise<Donation> {
    return this.request<Donation>('/donations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  static async cancelDonation(id: number, cancel_reason: string): Promise<Donation> {
    return this.request<Donation>(`/donations/${id}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ cancel_reason }),
    });
  }
}
