"use client";

import { useQuery } from "@tanstack/react-query";
import { BookOpen, CalendarRange, ClipboardList, Layers, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useMemo } from "react";

import { courseQueries } from "@/entities/course";
import { sectionQueries } from "@/entities/course-section";
import { REGISTRATION_STATUSES, registrationQueries } from "@/entities/registration";
import { pickCurrentSemester, semesterQueries } from "@/entities/semester";
import { studentQueries } from "@/entities/student";
import { Card, CardContent, CardHeader, CardTitle } from "@/shared/ui/card";
import { PageHeader } from "@/shared/ui/page-header";
import { Skeleton } from "@/shared/ui/skeleton";
import { StatCard } from "@/shared/ui/stat-card";
import { QueryState } from "@/shared/ui/states";

import type { ChartRow } from "./stat-bar-chart";

const StatBarChart = dynamic(() => import("./stat-bar-chart"), { ssr: false, loading: () => <Skeleton className="h-40 w-full" /> });

function ChartCard({ title, rows, unit, children }: { title: string; rows: ChartRow[] | undefined; unit?: string; children: React.ReactNode }) {
  return (
    <Card className="min-w-0 shadow-sm">
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {children}
        {/* The same numbers for screen readers, which cannot read the SVG. */}
        {rows && (
          <div className="sr-only">
            <table>
              <caption>{title}</caption>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.label}>
                    <th scope="row">{row.label}</th>
                    <td>
                      {row.value}
                      {unit}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

const STATUS_LABEL_KEYS: Record<string, string> = { Enrolled: "enrolled", Pending: "pending", Rejected: "rejected", Cancelled: "cancelled" };

export function AdminDashboardPage() {
  const t = useTranslations("pages.adminDashboard");
  const students = useQuery(studentQueries.total());
  const courses = useQuery(courseQueries.total());
  const sections = useQuery(sectionQueries.list());
  const registrations = useQuery(registrationQueries.list());
  const semesters = useQuery(semesterQueries.list());
  const current = semesters.data && pickCurrentSemester(semesters.data.filter((s) => s.is_active));

  const byStatus = useMemo<ChartRow[] | undefined>(
    () =>
      registrations.data &&
      REGISTRATION_STATUSES.map((status) => ({
        label: t(`chart.statusLabels.${STATUS_LABEL_KEYS[status]}`),
        value: registrations.data.filter((r) => r.status === status).length,
      })),
    [registrations.data, t],
  );
  const seatFill = useMemo<ChartRow[] | undefined>(() => {
    if (!sections.data || !semesters.data) return undefined;
    return semesters.data.map((semester) => {
      const own = sections.data.filter((s) => s.semester_id === semester.semester_id);
      const capacity = own.reduce((sum, s) => sum + s.capacity, 0);
      const enrolled = own.reduce((sum, s) => sum + s.enrolled_count, 0);
      return { label: semester.name, value: capacity ? Math.round((enrolled / capacity) * 100) : 0 };
    });
  }, [sections.data, semesters.data]);

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard label={t("stats.students")} value={students.data} icon={Users} />
        <StatCard label={t("stats.courses")} value={courses.data} icon={BookOpen} />
        <StatCard label={t("stats.sections")} value={sections.data?.length} icon={Layers} />
        <StatCard label={t("stats.registrations")} value={registrations.data?.length} icon={ClipboardList} />
        <StatCard label={t("stats.activeSemester")} value={semesters.data ? (current?.name ?? t("stats.noActiveSemester")) : undefined} icon={CalendarRange} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard title={t("chart.byStatusTitle")} rows={byStatus}>
          <QueryState query={registrations}>{() => <StatBarChart data={byStatus ?? []} />}</QueryState>
        </ChartCard>
        <ChartCard title={t("chart.seatFillTitle")} rows={seatFill} unit="%">
          <QueryState query={sections}>{() => <StatBarChart data={seatFill ?? []} unit="%" />}</QueryState>
        </ChartCard>
      </div>
    </>
  );
}
