import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Minus, ShieldCheck } from 'lucide-react';
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, LoadingState, PartialCoverageBanner } from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { UserRole } from '@/types/domain';
import { formatDateTime } from '@/utils/helpers';

const RBAC_MATRIX: {
  capability: string;
  administrator: boolean;
  pentester: boolean;
  developer: boolean;
  approver: boolean;
  management: boolean;
}[] = [
  { capability: 'Manage Users, RBAC & Toolchain Policy', administrator: true, pentester: false, developer: false, approver: false, management: false },
  { capability: 'Approve Scope Authorizations & Risk Acceptances', administrator: false, pentester: false, developer: false, approver: true, management: false },
  { capability: 'Configure & Queue Web / Android Assessments', administrator: true, pentester: true, developer: false, approver: false, management: false },
  { capability: 'Validate Candidates & Assign Assessed Severity', administrator: false, pentester: true, developer: false, approver: false, management: false },
  { capability: 'Inspect Verified Source References (Read-Only)', administrator: true, pentester: true, developer: true, approver: false, management: false },
  { capability: 'Submit Remediation PRs & Request Retests', administrator: false, pentester: false, developer: true, approver: false, management: false },
  { capability: 'Record Independent Retest Verdicts', administrator: false, pentester: true, developer: false, approver: false, management: false },
  { capability: 'View Executive Dashboards & Export Reports', administrator: true, pentester: true, developer: true, approver: true, management: true },
];

export function UsersRolesPage() {
  const queryClient = useQueryClient();
  const { currentUser } = useAppStore();
  const [search, setSearch] = useState('');

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['users'],
    queryFn: () => vaptApi.listUsers(),
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: UserRole }) =>
      vaptApi.updateUserRole(userId, role, currentUser.name, currentUser.role),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
  });

  const users = (data?.data ?? []).filter((u) => {
    const q = search.trim().toLowerCase();
    return (
      !q ||
      u.name.toLowerCase().includes(q) ||
      u.email.toLowerCase().includes(q) ||
      u.team.toLowerCase().includes(q) ||
      u.role.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Users & Roles (RBAC)"
        description="Separation-of-duties permission matrix across Administrators, Pentesters, Developers, Approvers, and Management."
      />

      <PartialCoverageBanner
        title="Server-Side RBAC Enforcement Notice"
        detail="Role updates below modify synthetic in-memory demonstration data only. Production access control, OIDC group claims, and separation-of-duties checks are enforced exclusively in FastAPI backend endpoints."
      />

      {/* Permission Matrix */}
      <Card>
        <CardHeader>
          <CardTitle>Role-Based Access Control Matrix</CardTitle>
          <CardDescription>
            Demonstrates separation of duties (e.g., Approvers authorize scope; Pentesters validate &amp; retest; Developers patch).
          </CardDescription>
        </CardHeader>
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="rbac-caption"
          className="table-scroll-region"
        >
          <table className="w-full min-w-[780px] border-collapse text-left text-xs">
            <caption id="rbac-caption" className="visually-hidden">
              Platform capability permissions by user role
            </caption>
            <thead className="border-y border-border-subtle bg-elevated/80 text-[11px] uppercase tracking-wider text-ink-secondary">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">Capability</th>
                <th scope="col" className="px-3 py-3 text-center font-semibold">Admin</th>
                <th scope="col" className="px-3 py-3 text-center font-semibold">Pentester</th>
                <th scope="col" className="px-3 py-3 text-center font-semibold">Developer</th>
                <th scope="col" className="px-3 py-3 text-center font-semibold">Approver</th>
                <th scope="col" className="px-3 py-3 text-center font-semibold">Management</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {RBAC_MATRIX.map((row) => (
                <tr key={row.capability} className="hover:bg-elevated/40">
                  <th scope="row" className="px-4 py-3 font-medium text-ink-primary">
                    {row.capability}
                  </th>
                  {(['administrator', 'pentester', 'developer', 'approver', 'management'] as const).map(
                    (roleKey) => (
                      <td key={roleKey} className="px-3 py-3 text-center">
                        {row[roleKey] ? (
                          <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-300">
                            <Check className="h-3.5 w-3.5" aria-label="Allowed" />
                          </span>
                        ) : (
                          <span className="inline-flex h-6 w-6 items-center justify-center text-ink-muted">
                            <Minus className="h-3.5 w-3.5" aria-label="Not permitted" />
                          </span>
                        )}
                      </td>
                    ),
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Directory */}
      {isLoading && <LoadingState label="Loading synthetic user directory..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to load user directory.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && (
        <Card>
          <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Synthetic User Directory ({users.length})</CardTitle>
              <CardDescription>All emails use RFC 2606 <code>.example</code> domains.</CardDescription>
            </div>
            <Input
              type="search"
              aria-label="Filter users"
              placeholder="Search name, email, or team..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="sm:w-64"
            />
          </CardHeader>
          <div tabIndex={0} role="region" aria-labelledby="users-caption" className="table-scroll-region">
            <table className="w-full min-w-[820px] border-collapse text-left text-xs">
              <caption id="users-caption" className="visually-hidden">
                Platform users, assigned roles, MFA status, and engagement access
              </caption>
              <thead className="border-y border-border-subtle bg-elevated/80 text-[11px] uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">User</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Team</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Role (Demo Editable)</th>
                  <th scope="col" className="px-4 py-3 font-semibold">MFA</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Engagements</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Last Active</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-elevated/40">
                    <th scope="row" className="px-4 py-3 font-normal">
                      <p className="font-semibold text-ink-primary">{u.name}</p>
                      <p className="font-mono text-[11px] text-ink-muted">{u.email}</p>
                    </th>
                    <td className="px-4 py-3 text-ink-secondary">{u.team}</td>
                    <td className="px-4 py-3">
                      <Select
                        aria-label={`Role for ${u.name}`}
                        value={u.role}
                        onChange={(e) =>
                          roleMutation.mutate({ userId: u.id, role: e.target.value as UserRole })
                        }
                        className="h-8 w-40 text-xs"
                      >
                        <option value="administrator">Administrator</option>
                        <option value="pentester">Pentester</option>
                        <option value="developer">Developer</option>
                        <option value="approver">Approver</option>
                        <option value="management">Management</option>
                      </Select>
                    </td>
                    <td className="px-4 py-3">
                      {u.mfaEnrolled ? (
                        <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                          <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                          Enrolled
                        </Badge>
                      ) : (
                        <Badge className="border-amber-500/45 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                          Pending MFA
                        </Badge>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                      {u.assignedEngagements.join(', ')}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-muted">
                      {formatDateTime(u.lastActiveAt)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
