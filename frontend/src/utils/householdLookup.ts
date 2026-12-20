import { ApiClient } from '../api';

export interface HouseholdLookupOption {
  id: number;
  household_code?: string | null;
  apartment_code?: string | null;
  head_name?: string | null;
  label: string;
}

export interface HouseholdLookupResult {
  items: HouseholdLookupOption[];
  error: string | null;
}

/**
 * Shared household search helper for TREASURER (and other roles without GET /households access),
 * combining GET /cashier/search and GET /search while surfacing API errors cleanly.
 */
export async function lookupHouseholdsByKeyword(
  queryText: string,
  includeCashierSearch: boolean
): Promise<HouseholdLookupResult> {
  const q = queryText.trim();
  if (!q) return { items: [], error: null };

  const resultsMap = new Map<number, HouseholdLookupOption>();

  const [cashierRes, searchRes] = await Promise.all([
    includeCashierSearch
      ? ApiClient.cashierSearch(q).then(
          (value) => ({ ok: true as const, value }),
          (reason: any) => ({ ok: false as const, reason })
        )
      : Promise.resolve({
          ok: true as const,
          value: [] as Awaited<ReturnType<typeof ApiClient.cashierSearch>>,
        }),
    ApiClient.globalSearch(q, 20).then(
      (value) => ({ ok: true as const, value }),
      (reason: any) => ({ ok: false as const, reason })
    ),
  ]);

  const errors: string[] = [];

  if (includeCashierSearch) {
    if (cashierRes.ok) {
      (cashierRes.value || []).forEach((ch) => {
        resultsMap.set(ch.household_id, {
          id: ch.household_id,
          household_code: ch.household_code,
          apartment_code: ch.apartment_code,
          head_name: ch.head_name,
          label: `${ch.apartment_code ? `Căn hộ ${ch.apartment_code}` : ch.household_code} (${ch.household_code})${
            ch.head_name ? ` - ${ch.head_name}` : ''
          }`,
        });
      });
    } else {
      errors.push(cashierRes.reason?.message || 'Không thể tra cứu hộ gia đình tại quầy.');
    }
  }

  if (searchRes.ok) {
    (searchRes.value.items || []).forEach((hit) => {
      const hhId = hit.entity_type === 'HOUSEHOLD' ? hit.entity_id : (hit.household_id ?? null);
      if (!hhId || resultsMap.has(hhId)) return;
      resultsMap.set(hhId, {
        id: hhId,
        label: `${hit.title}${hit.subtitle ? ` (${hit.subtitle})` : ''}`,
      });
    });
  } else {
    errors.push(searchRes.reason?.message || 'Không thể thực hiện tìm kiếm chung.');
  }

  const allFailed = (includeCashierSearch ? !cashierRes.ok : true) && !searchRes.ok;
  if (allFailed || (errors.length > 0 && resultsMap.size === 0)) {
    return {
      items: [],
      error: errors[0] || 'Không thể tra cứu thông tin hộ gia đình lúc này.',
    };
  }

  return {
    items: Array.from(resultsMap.values()),
    error: null,
  };
}
