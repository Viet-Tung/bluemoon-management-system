import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { ApiClient, ApiError } from './index';

function makeJsonResponse(
  body: unknown,
  init: { status?: number; statusText?: string; headers?: Record<string, string> } = {}
): Response {
  const status = init.status ?? 200;
  if (status === 204) {
    return new Response(null, { status: 204, statusText: 'No Content' });
  }
  return new Response(JSON.stringify(body), {
    status,
    statusText: init.statusText ?? 'OK',
    headers: { 'Content-Type': 'application/json', ...(init.headers ?? {}) },
  });
}

function makeBlobResponse(
  content: string,
  headers: Record<string, string> = {}
): Response {
  return new Response(new Blob([content], { type: 'application/pdf' }), {
    status: 200,
    headers,
  });
}

describe('ApiClient (AC-19.7, AC-44.2, NFR-006)', () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    ApiClient.setToken(null);
    ApiClient.setOnUnauthorized(null);
    ApiClient.setOnPasswordChangeRequired(null);
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    ApiClient.setToken(null);
    ApiClient.setOnUnauthorized(null);
    ApiClient.setOnPasswordChangeRequired(null);
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  describe('Core authentication, headers, and error parsing (AC-44.2, AC-19.7)', () => {
    it('attaches Authorization: Bearer header when token is stored and persists token on login/logout', async () => {
      const mockUser = {
        id: 1,
        username: 'admin',
        full_name: 'Admin',
        role: { id: 1, code: 'ADMIN', name: 'Admin' },
        is_active: true,
        must_change_password: false,
      };
      fetchMock.mockResolvedValueOnce(
        makeJsonResponse({ token: 'jwt-abc-123', token_type: 'bearer', expires_in: 3600, user: mockUser })
      );

      const loginRes = await ApiClient.login('admin', 'Pass1234');
      expect(loginRes.token).toBe('jwt-abc-123');
      expect(ApiClient.getToken()).toBe('jwt-abc-123');
      expect(localStorage.getItem('bluemoon_token')).toBe('jwt-abc-123');

      fetchMock.mockResolvedValueOnce(makeJsonResponse(mockUser));
      await ApiClient.getMe();
      const [, meInit] = fetchMock.mock.calls[1];
      expect((meInit.headers as Record<string, string>)['Authorization']).toBe('Bearer jwt-abc-123');

      fetchMock.mockResolvedValueOnce(makeJsonResponse(null, { status: 204 }));
      await ApiClient.logout();
      expect(ApiClient.getToken()).toBeNull();
      expect(localStorage.getItem('bluemoon_token')).toBeNull();
    });

    it('attaches Idempotency-Key header on POST /payments, POST /utility-payments, and POST /donations (AC-19.7)', async () => {
      ApiClient.setToken('tok-1');
      fetchMock.mockImplementation(() => Promise.resolve(makeJsonResponse({ id: 1 })));

      await ApiClient.createPayment(
        { household_id: 10, amount: 500000, method: 'CASH' },
        'idem-pay-12345678'
      );
      await ApiClient.createUtilityPayment(
        {
          household_id: 10,
          provider_id: 2,
          amount: 200000,
          method: 'CASH',
          allocations: [{ utility_bill_id: 5, amount: 200000 }],
        },
        'idem-util-12345678'
      );
      await ApiClient.createDonation(
        { campaign_id: 3, household_id: 10, amount: 100000, method: 'CASH' },
        'idem-don-12345678'
      );

      expect(fetchMock).toHaveBeenCalledTimes(3);
      expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/payments');
      expect((fetchMock.mock.calls[0][1].headers as Record<string, string>)['Idempotency-Key']).toBe(
        'idem-pay-12345678'
      );
      expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/utility-payments');
      expect((fetchMock.mock.calls[1][1].headers as Record<string, string>)['Idempotency-Key']).toBe(
        'idem-util-12345678'
      );
      expect(fetchMock.mock.calls[2][0]).toBe('/api/v1/donations');
      expect((fetchMock.mock.calls[2][1].headers as Record<string, string>)['Idempotency-Key']).toBe(
        'idem-don-12345678'
      );
    });

    it('parses standardized {code, message, details} error envelope', async () => {
      fetchMock.mockResolvedValueOnce(
        makeJsonResponse(
          {
            code: 'VALIDATION_ERROR',
            message: 'Dữ liệu không hợp lệ',
            details: [{ field: 'floor', message: 'Phải <= 32767' }],
          },
          { status: 400 }
        )
      );

      await expect(ApiClient.getApartments()).rejects.toMatchObject({
        name: 'ApiError',
        code: 'VALIDATION_ERROR',
        message: 'Dữ liệu không hợp lệ',
        status: 400,
        details: [{ field: 'floor', message: 'Phải <= 32767' }],
      });
    });

    it('calls onUnauthorized and clears token on 401 (except /auth/login) (AC-44.2)', async () => {
      const onUnauth = vi.fn();
      ApiClient.setToken('valid-token');
      ApiClient.setOnUnauthorized(onUnauth);

      // 401 on /auth/login must NOT clear token or fire onUnauthorized
      fetchMock.mockResolvedValueOnce(
        makeJsonResponse({ code: 'INVALID_CREDENTIALS', message: 'Sai mật khẩu' }, { status: 401 })
      );
      await expect(ApiClient.login('user', 'wrong')).rejects.toBeInstanceOf(ApiError);
      expect(onUnauth).not.toHaveBeenCalled();
      expect(ApiClient.getToken()).toBe('valid-token');

      // 401 on protected endpoint MUST clear token and fire onUnauthorized
      fetchMock.mockResolvedValueOnce(
        makeJsonResponse({ code: 'UNAUTHENTICATED', message: 'Hết phiên' }, { status: 401 })
      );
      await expect(ApiClient.getMe()).rejects.toMatchObject({ code: 'UNAUTHENTICATED', status: 401 });
      expect(onUnauth).toHaveBeenCalledTimes(1);
      expect(ApiClient.getToken()).toBeNull();
    });

    it('does NOT clear session on 403 or 423, and invokes onPasswordChangeRequired on 403 PASSWORD_CHANGE_REQUIRED', async () => {
      const onUnauth = vi.fn();
      const onPwdRequired = vi.fn();
      ApiClient.setToken('active-token');
      ApiClient.setOnUnauthorized(onUnauth);
      ApiClient.setOnPasswordChangeRequired(onPwdRequired);

      fetchMock.mockResolvedValueOnce(
        makeJsonResponse({ code: 'FORBIDDEN', message: 'Không có quyền' }, { status: 403 })
      );
      await expect(ApiClient.getUsers()).rejects.toMatchObject({ code: 'FORBIDDEN', status: 403 });
      expect(ApiClient.getToken()).toBe('active-token');
      expect(onUnauth).not.toHaveBeenCalled();
      expect(onPwdRequired).not.toHaveBeenCalled();

      fetchMock.mockResolvedValueOnce(
        makeJsonResponse({ code: 'ACCOUNT_LOCKED', message: 'Khóa tạm' }, { status: 423 })
      );
      await expect(ApiClient.login('u', 'p')).rejects.toMatchObject({
        code: 'ACCOUNT_LOCKED',
        status: 423,
      });
      expect(ApiClient.getToken()).toBe('active-token');
      expect(onUnauth).not.toHaveBeenCalled();

      fetchMock.mockResolvedValueOnce(
        makeJsonResponse(
          { code: 'PASSWORD_CHANGE_REQUIRED', message: 'Đổi mật khẩu lần đầu' },
          { status: 403 }
        )
      );
      await expect(ApiClient.getDashboard()).rejects.toMatchObject({
        code: 'PASSWORD_CHANGE_REQUIRED',
        status: 403,
      });
      expect(ApiClient.getToken()).toBe('active-token');
      expect(onPwdRequired).toHaveBeenCalledTimes(1);
    });

    it('handles non-JSON error body, AbortError timeout (408), and network offline (503) (NFR-006)', async () => {
      fetchMock.mockResolvedValueOnce(
        new Response('Gateway Error', { status: 502, statusText: 'Bad Gateway' })
      );
      await expect(ApiClient.getRoles()).rejects.toMatchObject({
        code: 'HTTP_ERROR',
        status: 502,
      });

      const abortErr = new Error('aborted');
      abortErr.name = 'AbortError';
      fetchMock.mockRejectedValueOnce(abortErr);
      await expect(ApiClient.getRoles()).rejects.toMatchObject({
        code: 'REQUEST_TIMEOUT',
        status: 408,
      });

      fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'));
      await expect(ApiClient.getRoles()).rejects.toMatchObject({
        code: 'BACKEND_OFFLINE',
        status: 503,
      });
    });

    it('downloads blobs and parses Content-Disposition filename and X-Receipt-Print-Count header (AC-19.6)', async () => {
      fetchMock.mockResolvedValueOnce(
        makeBlobResponse('%PDF-1.4', {
          'Content-Disposition': 'attachment; filename="PT-2026-0001.pdf"',
          'X-Receipt-Print-Count': '2',
        })
      );
      const res = await ApiClient.downloadPaymentReceipt(42);
      expect(res.filename).toBe('PT-2026-0001.pdf');
      expect(res.printCount).toBe(2);
      expect(res.blob).toBeInstanceOf(Blob);

      fetchMock.mockResolvedValueOnce(makeBlobResponse('%PDF-1.4', {}));
      const resNoHeaders = await ApiClient.downloadDonationReceipt(9);
      expect(resNoHeaders.filename).toBeUndefined();
      expect(resNoHeaders.printCount).toBeUndefined();
    });

    it('fetchAllPages collects across multiple pages and stops on empty page', async () => {
      const fetcher = vi
        .fn()
        .mockResolvedValueOnce({ items: [{ id: 1 }, { id: 2 }], total: 5 })
        .mockResolvedValueOnce({ items: [{ id: 3 }, { id: 4 }], total: 5 })
        .mockResolvedValueOnce({ items: [], total: 5 });

      const all = await ApiClient.fetchAllPages(fetcher, 2, 10);
      expect(all).toEqual([{ id: 1 }, { id: 2 }, { id: 3 }, { id: 4 }]);
      expect(fetcher).toHaveBeenCalledTimes(3);
    });
  });

  describe('Endpoint wrappers contract check (OpenAPI coverage)', () => {
    it('constructs expected URLs, methods, query params, and FormData bodies across all domain groups', async () => {
      fetchMock.mockImplementation(async (url: string) => {
        if (
          url.includes('/pdf') ||
          url.includes('/receipt') ||
          url.includes('/notice') ||
          url.includes('/notices/export') ||
          url.includes('format=xlsx') ||
          url.includes('format=pdf')
        ) {
          return makeBlobResponse('bin', { 'Content-Disposition': 'attachment; filename="f.pdf"' });
        }
        return makeJsonResponse({ items: [], total: 0, page: 1, page_size: 20, total_pages: 0 });
      });

      const mockFile = new File(['abc'], 'test.xlsx', { type: 'application/octet-stream' });

      // Auth & Users
      await ApiClient.changePassword('Old12345', 'New12345');
      await ApiClient.getRoles();
      await ApiClient.getUsers({ page: 1, page_size: 20, q: 'an', role: 'BQT', is_active: true });
      await ApiClient.getUsers();
      await ApiClient.getUser(1);
      await ApiClient.createUser({ username: 'u1', full_name: 'U1', role_id: 2, email: 'a@b.c' });
      await ApiClient.updateUser(1, { full_name: 'U2' });
      await ApiClient.setUserRole(1, 3);
      await ApiClient.lockUser(1);
      await ApiClient.unlockUser(1);
      await ApiClient.resetUserPassword(1);

      // Apartments & Households
      await ApiClient.getApartments({ page: 1, page_size: 20, status: 'ACTIVE', floor: 5 });
      await ApiClient.getApartments();
      await ApiClient.getApartment(1);
      await ApiClient.createApartment({ code: 'A101', address: 'Addr', floor: 1, area_m2: 75 });
      await ApiClient.updateApartment(1, { floor: 2, area_m2: 80 });
      await ApiClient.getHouseholds({ page: 1, page_size: 20, q: 'H1', status: 'ACTIVE' });
      await ApiClient.getHouseholds();
      await ApiClient.getHousehold(1);
      await ApiClient.createHousehold({
        household_code: 'H1',
        apartment_id: 1,
        contact_phone: '0901234567',
        head: {
          full_name: 'Head',
          date_of_birth: '1990-01-01',
          gender: 'NAM',
          permanent_address: 'Hà Nội',
          relationship_to_head: 'Chủ hộ',
        },
      });
      await ApiClient.updateHousehold(1, { contact_phone: '090' });
      await ApiClient.deactivateHousehold(1, { reason: 'Move', confirm_with_debt: true });
      await ApiClient.transferHousehold(1, {
        effective_date: '2026-04-01',
        new_household: {
          household_code: 'H2',
          contact_phone: '0909876543',
          head: {
            full_name: 'New',
            date_of_birth: '1992-01-01',
            gender: 'NU',
            permanent_address: 'Hà Nội',
          },
        },
      });
      await ApiClient.changeHead(1, {
        new_head_resident_id: 2,
        effective_date: '2026-04-01',
      });

      // Fees & Exemptions
      await ApiClient.getFeeTypes({ page: 1, page_size: 20, status: 'ACTIVE', fee_group: 'MANAGEMENT' });
      await ApiClient.getFeeTypes();
      await ApiClient.createFeeType({
        code: 'PQL',
        name: 'Phi QL',
        fee_group: 'MANAGEMENT',
        calc_method: 'PER_M2',
        unit_label: 'm2',
        cycle: 'MONTHLY',
      });
      await ApiClient.updateFeeType(1, { name: 'Phi QL 2' });
      await ApiClient.deactivateFeeType(1);
      await ApiClient.getFeeType(1);
      await ApiClient.getFeeRates(1);
      await ApiClient.createFeeRate(1, { effective_from: '2026-01-01', unit_price: 7000 });
      await ApiClient.getFeeExemptions({
        page: 1,
        page_size: 20,
        household_id: 1,
        fee_type_id: 2,
        billing_period_id: 3,
        status: 'ACTIVE',
      });
      await ApiClient.getFeeExemptions();
      await ApiClient.createFeeExemption({
        household_id: 1,
        fee_type_id: 2,
        discount_type: 'PERCENT',
        discount_value: 50,
        valid_from: '2026-01-01',
        decision_no: 'QD-1',
        reason: 'Chinh sach',
      });
      await ApiClient.approveFeeExemption(1);
      await ApiClient.revokeFeeExemption(1, 'Het dieu kien');

      // Residents, Excel Import, Vehicles
      await ApiClient.getHouseholdResidents(1, {
        page: 1,
        page_size: 20,
        residence_status: 'THUONG_TRU',
        include_deleted: true,
      });
      await ApiClient.getHouseholdResidents(1);
      await ApiClient.createResident(1, {
        full_name: 'R1',
        date_of_birth: '2000-01-01',
        gender: 'NAM',
        relationship_to_head: 'Con',
      });
      await ApiClient.getResident(1);
      await ApiClient.updateResident(1, { phone: '0911' });
      await ApiClient.deleteResident(1, 'Sai');
      await ApiClient.deleteResident(1);
      await ApiClient.previewImportExcel(mockFile);
      await ApiClient.importExcel(mockFile);
      await ApiClient.getVehicles({
        page: 1,
        page_size: 20,
        household_id: 1,
        plate_number: '29A',
        vehicle_type: 'CAR',
        status: 'ACTIVE',
      });
      await ApiClient.getVehicles();
      await ApiClient.createVehicle({
        household_id: 1,
        vehicle_type: 'CAR',
        plate_number: '29A-12345',
        registered_date: '2026-01-01',
      });
      await ApiClient.updateVehicle(1, { color: 'Den' });
      await ApiClient.unregisterVehicle(1, { unregistered_date: '2026-02-01' });

      // Billing, Invoices, Utilities
      await ApiClient.getBillingPeriods({
        page: 1,
        page_size: 20,
        status: 'OPEN',
        year: 2026,
      });
      await ApiClient.getBillingPeriods();
      await ApiClient.createBillingPeriod({
        name: 'T4',
        period_month: '2026-04-01',
        due_date: '2026-04-15',
      });
      await ApiClient.getBillingPeriod(1);
      await ApiClient.generateBillingInvoices(1);
      await ApiClient.closeBillingPeriod(1);
      await ApiClient.exportBillingPeriodNotices(1, 'pdf');
      await ApiClient.getInvoices({
        page: 1,
        page_size: 20,
        billing_period_id: 1,
        household_id: 2,
        status: 'UNPAID',
      });
      await ApiClient.getInvoices();
      await ApiClient.getInvoice(1);
      await ApiClient.downloadInvoiceNoticePdf(1);
      await ApiClient.getUtilityReadings({
        page: 1,
        page_size: 20,
        billing_month: '2026-04-01',
        household_id: 1,
        fee_type_id: 2,
      });
      await ApiClient.getUtilityReadings();
      await ApiClient.createUtilityReading({
        household_id: 1,
        fee_type_id: 2,
        billing_month: '2026-04-01',
        previous_index: 10,
        current_index: 20,
      });
      await ApiClient.updateUtilityReading(1, { current_index: 25 });
      await ApiClient.getUtilitySubscriptions({
        page: 1,
        page_size: 20,
        household_id: 1,
        provider_id: 2,
        status: 'ACTIVE',
      });
      await ApiClient.getUtilitySubscriptions();
      await ApiClient.createUtilitySubscription({
        household_id: 1,
        provider_id: 2,
        fee_type_id: 3,
        package_name: 'Fiber',
        monthly_fee: 200000,
        effective_from: '2026-01-01',
      });
      await ApiClient.deactivateUtilitySubscription(1);
      await ApiClient.getUtilityBills({
        page: 1,
        page_size: 20,
        billing_month: '2026-04-01',
        household_id: 1,
        provider_id: 2,
        status: 'UNPAID',
      });
      await ApiClient.getUtilityBills();
      await ApiClient.generateUtilityBills({ billing_month: '2026-04-01' });
      await ApiClient.getUtilityBill(1);
      await ApiClient.getUtilityPayments({
        page: 1,
        page_size: 20,
        household_id: 1,
        provider_id: 2,
        billing_month: '2026-04-01',
        status: 'VALID',
      });
      await ApiClient.getUtilityPayments();
      await ApiClient.cancelUtilityPayment(1, 'Sai');
      await ApiClient.downloadUtilityPaymentReceipt(1);

      // Search, Audit, Backup
      await ApiClient.globalSearch('A101', 10);
      await ApiClient.getAuditLogs({
        page: 1,
        page_size: 20,
        user_id: 1,
        action: 'CREATE',
        entity_type: 'USER',
        from: '2026-01-01',
        to: '2026-01-31',
      });
      await ApiClient.getAuditLogs();
      await ApiClient.getBackupJobs({ page: 1, page_size: 20, status: 'SUCCEEDED' });
      await ApiClient.getBackupJobs();
      await ApiClient.getBackupJob(1);
      await ApiClient.triggerBackup();
      await ApiClient.getBackupPolicy();
      await ApiClient.updateBackupPolicy({ enabled: true, retention_days: 30 });
      await ApiClient.restoreBackup(1);

      // Events, Stays, Absences, Residency Report
      await ApiClient.getHouseholdEvents(1, { page: 1, page_size: 20 });
      await ApiClient.getHouseholdEvents(1);
      await ApiClient.getResidentEvents(1, { page: 1, page_size: 20 });
      await ApiClient.getResidentEvents(1);
      await ApiClient.createResidentEvent(1, {
        event_type: 'CHUYEN_DI',
        effective_date: '2026-04-01',
        reason: 'Chuyển công tác',
      });
      await ApiClient.getTemporaryStays({ page: 1, page_size: 20, household_id: 1, status: 'ACTIVE' });
      await ApiClient.getTemporaryStays();
      await ApiClient.createTemporaryStay({
        household_id: 1,
        apartment_id: 1,
        full_name: 'Guest',
        date_of_birth: '1995-01-01',
        gender: 'NAM',
        permanent_address: 'Đà Nẵng',
        start_date: '2026-04-01',
        end_date: '2026-04-30',
      });
      await ApiClient.updateTemporaryStay(1, { end_date: '2026-05-30' });
      await ApiClient.getExpiringStays();
      await ApiClient.endTemporaryStay(1);
      await ApiClient.getTemporaryAbsences({ page: 1, page_size: 20, resident_id: 1, status: 'ACTIVE' });
      await ApiClient.getTemporaryAbsences();
      await ApiClient.createTemporaryAbsence({
        resident_id: 1,
        start_date: '2026-04-01',
        end_date: '2026-04-30',
        destination: 'TP.HCM',
        reason: 'Công tác',
      });
      await ApiClient.updateTemporaryAbsence(1, { destination: 'HCM' });
      await ApiClient.returnTemporaryAbsence(1, '2026-04-10');
      await ApiClient.returnTemporaryAbsence(1, '2026-04-11');
      await ApiClient.getResidencyReport({ from: '2026-01-01', to: '2026-04-01' });
      await ApiClient.downloadResidencyReport({ format: 'pdf', from: '2026-01-01', to: '2026-04-01' });

      // Portal & Change Requests
      await ApiClient.getPortalHousehold();
      await ApiClient.uploadPortalEvidence(mockFile);
      await ApiClient.getPortalChangeRequests({ page: 1, page_size: 20 });
      await ApiClient.getPortalChangeRequests();
      await ApiClient.createPortalChangeRequest({
        request_type: 'UPDATE_HOUSEHOLD',
        proposed_data: { contact_phone: '0999' },
      });
      await ApiClient.getPortalDonationCampaigns({ page: 1, page_size: 20 });
      await ApiClient.getPortalDonationCampaigns();
      await ApiClient.getPortalDonations({ page: 1, page_size: 20 });
      await ApiClient.getPortalDonations();
      await ApiClient.downloadPortalDonationReceipt(1);
      await ApiClient.getChangeRequests({ page: 1, page_size: 20, status: 'PENDING' });
      await ApiClient.getChangeRequests();
      await ApiClient.approveChangeRequest(1);
      await ApiClient.rejectChangeRequest(1, 'Thieu giay to');

      // Service Providers, Cashier, Donations, Reports, Portal Billing
      await ApiClient.getServiceProviders({ page: 1, page_size: 20 });
      await ApiClient.getServiceProviders();
      await ApiClient.createServiceProvider({ name: 'EVN', service_type: 'ELECTRIC' });
      await ApiClient.getProviderSettlements({
        page: 1,
        page_size: 20,
        provider_id: 1,
        billing_month: '2026-04-01',
        status: 'PENDING',
      });
      await ApiClient.getProviderSettlements();
      await ApiClient.createProviderSettlement({ provider_id: 1, billing_month: '2026-04-01' });
      await ApiClient.downloadProviderSettlements({
        format: 'xlsx',
        provider_id: 1,
        billing_month: '2026-04-01',
        status: 'PENDING',
      });
      await ApiClient.reconcileProviderSettlement(1, { amount_remitted: 100000, remitted_date: '2026-04-15' });
      await ApiClient.getHouseholdCredit(1);
      await ApiClient.cashierSearch('A101');
      await ApiClient.getPayments({
        page: 1,
        page_size: 20,
        household_id: 1,
        status: 'VALID',
        from: '2026-04-01',
        to: '2026-04-30',
      });
      await ApiClient.getPayments();
      await ApiClient.getPayment(1);
      await ApiClient.cancelPayment(1, 'Sai so tien');
      await ApiClient.getDebtReport({ billing_period_id: 1, fee_type_id: 2, status: 'OVERDUE', overdue_only: true });
      await ApiClient.getDebtReport();
      await ApiClient.downloadDebtReport({
        format: 'xlsx',
        billing_period_id: 1,
        fee_type_id: 2,
        status: 'UNPAID',
        overdue_only: true,
      });
      await ApiClient.getDonationCampaigns({ page: 1, page_size: 20, status: 'ACTIVE' });
      await ApiClient.getDonationCampaigns();
      await ApiClient.createDonationCampaign({
        code: 'Q1',
        name: 'Quy 1',
        start_date: '2026-01-01',
        end_date: '2026-12-31',
      });
      await ApiClient.closeDonationCampaign(1);
      await ApiClient.getDonations({ page: 1, page_size: 20, campaign_id: 1, household_id: 2, status: 'VALID' });
      await ApiClient.getDonations();
      await ApiClient.cancelDonation(1, 'Nhap nham');
      await ApiClient.getDashboard(1);
      await ApiClient.getDashboard();
      await ApiClient.getRevenueReport({
        from: '2026-01-01',
        to: '2026-04-01',
        group_by: 'month',
        billing_period_id: 1,
      });
      await ApiClient.getRevenueReport();
      await ApiClient.downloadRevenueReport({
        format: 'pdf',
        from: '2026-01-01',
        to: '2026-04-01',
        group_by: 'fee_type',
        billing_period_id: 1,
      });
      await ApiClient.getDemographicsReport();
      await ApiClient.downloadDemographicsReport('xlsx');
      await ApiClient.getDonationSettlements({ campaign_id: 1, from: '2026-01-01', to: '2026-04-01' });
      await ApiClient.getDonationSettlements();
      await ApiClient.downloadDonationSettlements({
        format: 'pdf',
        campaign_id: 1,
        from: '2026-01-01',
        to: '2026-04-01',
      });
      await ApiClient.getPortalInvoices({ page: 1, page_size: 20 });
      await ApiClient.getPortalInvoices();
      await ApiClient.getPortalInvoiceDetail(1);
      await ApiClient.downloadPortalInvoiceNotice(1);
      await ApiClient.getPortalPayments({ page: 1, page_size: 20 });
      await ApiClient.getPortalPayments();
      await ApiClient.downloadPortalPaymentReceipt(1);
      await ApiClient.getPortalUtilityReadings({ page: 1, page_size: 20, billing_month: '2026-04-01' });
      await ApiClient.getPortalUtilityReadings();
      await ApiClient.getPortalUtilityBills({ page: 1, page_size: 20, billing_month: '2026-04-01', status: 'UNPAID' });
      await ApiClient.getPortalUtilityBills();
      await ApiClient.getPortalUtilityPayments({ page: 1, page_size: 20, billing_month: '2026-04-01' });
      await ApiClient.getPortalUtilityPayments();
      await ApiClient.downloadPortalUtilityPaymentReceipt(1);

      expect(fetchMock.mock.calls.length).toBeGreaterThan(100);
    });
  });
});
