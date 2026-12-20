import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Building2,
  Users,
  Car,
  FileText,
  BadgePercent,
  Receipt,
  ShieldCheck,
  Database,
  UserCog,
  CalendarClock,
  Handshake,
  Wallet,
  HeartHandshake,
  Home,
  FileCheck2,
  Gauge,
  BarChart3,
} from 'lucide-react';
import { useAuth } from '../../context/useAuth';
import { RoleCode } from '../../types';
import { getRoleDisplayName } from '../../utils/rbac';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ collapsed }) => {
  const { hasRole, role, user } = useAuth();

  const navGroups: Array<{
    title: string;
    titleByRole?: Partial<Record<RoleCode, string>>;
    items: Array<{
      name: string;
      nameByRole?: Partial<Record<RoleCode, string>>;
      path: string;
      icon: React.ComponentType<{ className?: string }>;
      roles: RoleCode[];
    }>;
  }> = [
    {
      title: 'Tổng quan',
      items: [
        {
          name: 'Dashboard',
          path: '/dashboard',
          icon: LayoutDashboard,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Báo cáo & Thống kê',
          path: '/reports',
          icon: BarChart3,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Cổng thông tin cư dân',
          path: '/portal',
          icon: Home,
          roles: ['RESIDENT'],
        },
      ],
    },
    {
      title: 'Quản lý Cư dân & Tài sản',
      items: [
        {
          name: 'Căn hộ & Hộ',
          path: '/apartments',
          icon: Building2,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Nhân khẩu & Nhập Excel',
          path: '/residents',
          icon: Users,
          roles: ['BQT'],
        },
        {
          name: 'Tạm trú & Tạm vắng',
          path: '/temporary-stays',
          icon: CalendarClock,
          roles: ['BQT'],
        },
        {
          name: 'Báo cáo nhân khẩu',
          path: '/police-report',
          icon: FileText,
          roles: ['BQT'],
        },
        {
          name: 'Phương tiện gửi xe',
          path: '/vehicles',
          icon: Car,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Duyệt sửa hồ sơ cư dân',
          path: '/change-requests',
          icon: FileCheck2,
          roles: ['BQT'],
        },
      ],
    },
    {
      title: 'Quản lý Khoản thu & Hóa đơn',
      titleByRole: {
        BQT: 'Giám sát Thu phí & Phê duyệt',
      },
      items: [
        {
          name: 'Danh mục khoản thu',
          path: '/fee-catalog',
          icon: FileText,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Chính sách miễn giảm',
          path: '/fee-exemptions',
          icon: BadgePercent,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Kỳ thu & Giấy báo phí',
          path: '/billing',
          icon: Receipt,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Thu hộ tiện ích',
          path: '/utilities',
          icon: Gauge,
          roles: ['BQT', 'ACCOUNTANT'],
        },
        {
          name: 'Nhà cung cấp & Đối soát',
          path: '/service-providers',
          icon: Handshake,
          roles: ['BQT', 'ACCOUNTANT', 'TREASURER'],
        },
        {
          name: 'Quầy thu ngân & Công nợ',
          nameByRole: {
            BQT: 'Theo dõi Công nợ',
          },
          path: '/cashier',
          icon: Wallet,
          roles: ['TREASURER', 'ACCOUNTANT', 'BQT'],
        },
        {
          name: 'Quỹ đóng góp tự nguyện',
          path: '/donations',
          icon: HeartHandshake,
          roles: ['BQT', 'ACCOUNTANT', 'TREASURER'],
        },
      ],
    },
    {
      title: 'Quản trị hệ thống',
      items: [
        {
          name: 'Tài khoản & Phân quyền',
          path: '/admin/users',
          icon: UserCog,
          roles: ['ADMIN'],
        },
        {
          name: 'Nhật ký hoạt động',
          path: '/admin/audit-logs',
          icon: ShieldCheck,
          roles: ['ADMIN'],
        },
        {
          name: 'Sao lưu dữ liệu',
          path: '/admin/backups',
          icon: Database,
          roles: ['ADMIN'],
        },
      ],
    },
  ];

  return (
    <aside
      className={`no-print fixed top-0 left-0 bottom-0 z-40 bg-slate-900 text-slate-300 border-r border-slate-800 transition-all duration-300 flex flex-col ${
        collapsed ? 'w-20' : 'w-64'
      }`}
    >
      {/* Brand Header */}
      <div className="h-16 flex items-center px-5 border-b border-slate-800 gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white font-black text-lg shadow-md shadow-blue-500/20 flex-shrink-0">
          BM
        </div>
        {!collapsed && (
          <div className="min-w-0">
            <h1 className="text-sm font-bold text-white tracking-tight truncate">BlueMoon</h1>
            <p className="text-[11px] text-slate-400 truncate">Hệ thống Quản lý Chung cư</p>
          </div>
        )}
      </div>

      {/* Navigation List */}
      <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        {navGroups.map((group, gIdx) => {
          const visibleItems = group.items.filter((item) =>
            item.roles.some((r) => hasRole(r))
          );
          if (visibleItems.length === 0) return null;

          const groupTitle = (role && group.titleByRole?.[role]) || group.title;

          return (
            <div key={gIdx} className="space-y-1">
              {!collapsed && (
                <p className="px-3 text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-2">
                  {groupTitle}
                </p>
              )}
              {visibleItems.map((item, iIdx) => {
                const Icon = item.icon;
                const itemName = (role && item.nameByRole?.[role]) || item.name;
                return (
                  <NavLink
                    key={iIdx}
                    to={item.path}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-medium transition-all ${
                        isActive
                          ? 'bg-blue-600 text-white font-semibold shadow-sm shadow-blue-500/20'
                          : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                      }`
                    }
                    title={collapsed ? itemName : undefined}
                  >
                    <Icon className="w-4 h-4 flex-shrink-0" />
                    {!collapsed && <span className="truncate flex-1">{itemName}</span>}
                  </NavLink>
                );
              })}
            </div>
          );
        })}
      </div>

      {/* Bottom Role Info */}
      <div className="p-3 border-t border-slate-800">
        {!collapsed ? (
          <div className="bg-slate-800/60 rounded-xl p-2.5 flex items-center justify-between text-xs">
            <div className="truncate">
              <p className="text-[11px] text-slate-400">Vai trò hiện tại</p>
              <p className="text-white font-semibold truncate mt-0.5">
                {getRoleDisplayName(role) || user?.role?.name}
              </p>
            </div>
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          </div>
        ) : (
          <div className="flex justify-center" title={`Vai trò: ${getRoleDisplayName(role) || user?.role?.name}`}>
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
          </div>
        )}
      </div>
    </aside>
  );
};
