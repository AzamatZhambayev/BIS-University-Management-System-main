"use client";

import { useMutation, useQueries, useQuery } from "@tanstack/react-query";
import {
  ArrowDownRight,
  ArrowUpRight,
  Calculator,
  CheckCircle2,
  CircleHelp,
  GraduationCap,
  Info,
  RefreshCw,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { useMemo, useState } from "react";

import { gradeQueries } from "@/entities/grade";
import type { CourseGrade, StudentGrades } from "@/entities/grade";
import { getErrorMessage } from "@/shared/api";
import { Button } from "@/shared/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/shared/ui/card";
import { Input } from "@/shared/ui/input";
import { PageHeader } from "@/shared/ui/page-header";
import { Skeleton } from "@/shared/ui/skeleton";

import { forecastApi, type ForecastInput, type ForecastResult, type SectionTarget } from "../api/forecast";

type Marks = { a1: string; a2: string; exam: string };
type MarkKey = keyof Marks;

const EMPTY_MARKS: Marks = { a1: "", a2: "", exam: "" };

const fmt = (value: number | null | undefined) =>
  value === null || value === undefined ? "—" : value.toFixed(2);

function numberOrUndefined(value: string): number | undefined {
  if (value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function getInitialMarks(grades: StudentGrades | undefined): Record<number, Marks> {
  const result: Record<number, Marks> = {};
  for (const semester of grades?.semesters ?? []) {
    for (const course of semester.courses) {
      result[course.section_id] = {
        a1: course.attestation_1 == null ? "" : String(course.attestation_1),
        a2: course.attestation_2 == null ? "" : String(course.attestation_2),
        exam: course.final_exam == null ? "" : String(course.final_exam),
      };
    }
  }
  return result;
}

function gpaFromCourses(courses: CourseGrade[], projected: ForecastResult | undefined) {
  const projectedById = new Map<number, ForecastResult["courses"][number]>(
    projected?.courses.map((course) => [course.section_id, course] as const) ?? [],
  );
  let weighted = 0;
  let credits = 0;
  for (const course of courses) {
    const result = projectedById.get(course.section_id);
    const points = result
      ? result.projected_grade_points
      : course.grade_points;
    if (points !== null && points !== undefined) {
      weighted += course.credits * points;
      credits += course.credits;
    }
  }
  return credits ? weighted / credits : null;
}

function Metric({ label, value, hint, icon: Icon }: {
  label: string; value: string; hint: string; icon: typeof GraduationCap;
}) {
  return (
    <Card className="overflow-hidden shadow-sm">
      <CardContent className="flex items-start justify-between gap-3 p-5">
        <div className="min-w-0">
          <p className="text-muted-foreground text-sm">{label}</p>
          <p className="mt-2 text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
          <p className="text-muted-foreground mt-1 text-xs">{hint}</p>
        </div>
        <span className="bg-primary/10 text-primary grid size-10 shrink-0 place-items-center rounded-xl">
          <Icon className="size-5" aria-hidden />
        </span>
      </CardContent>
    </Card>
  );
}

function MarkField({ label, value, max, onChange }: {
  label: string; value: string; max: number; onChange: (value: string) => void;
}) {
  return (
    <label className="block min-w-0 space-y-1">
      <span className="text-muted-foreground text-xs font-medium">{label} <span className="opacity-60">/ {max}</span></span>
      <Input
        type="number"
        min={0}
        max={max}
        step="0.01"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 tabular-nums"
        placeholder="—"
      />
    </label>
  );
}

function TargetsPanel({ target, loading, error }: {
  target?: SectionTarget; loading: boolean; error?: string;
}) {
  if (loading) return <div className="h-24 animate-pulse rounded-lg bg-muted/60" />;
  if (error) return <p className="text-muted-foreground text-xs">{error}</p>;
  if (!target) return <p className="text-muted-foreground text-xs">Enter the attestation marks to see the exam thresholds.</p>;
  return (
    <div className="mt-3 rounded-xl border bg-muted/25 p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold">Exam mark needed</p>
        <span className={`rounded-full px-2 py-1 text-[10px] font-semibold ${target.admitted ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400" : "bg-amber-500/10 text-amber-700 dark:text-amber-400"}`}>
          {target.admitted ? "Admitted to the exam" : "Not admitted (30+ needed)"}
        </span>
      </div>
      <div className="grid grid-cols-5 gap-1.5">
        {target.options.map((option) => (
          <div key={option.letter} className="rounded-lg bg-background px-1.5 py-2 text-center">
            <p className="text-xs font-bold">{option.letter}</p>
            <p className={`mt-1 text-sm font-semibold tabular-nums ${option.reachable ? "text-foreground" : "text-muted-foreground"}`}>
              {option.reachable ? fmt(option.required_final_exam) : "—"}
            </p>
            <p className="text-muted-foreground text-[9px]">points</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function GradeForecastPage() {
  const gradesQuery = useQuery(gradeQueries.of());
  const grades = gradesQuery.data;
  // Marks the student has edited; everything else falls back to the real marks from the transcript.
  const [edited, setEdited] = useState<Record<number, Marks>>({});
  const [targetGpa, setTargetGpa] = useState("3.50");
  const [nextCredits, setNextCredits] = useState("30");
  const [result, setResult] = useState<ForecastResult>();
  const [selectedSemesterId, setSelectedSemesterId] = useState<number | null>(null);
  const apiError = (error: unknown) => getErrorMessage(error);

  const initialMarks = useMemo(() => getInitialMarks(grades), [grades]);
  const marks = useMemo(() => ({ ...initialMarks, ...edited }), [initialMarks, edited]);
  const activeSemesterId = selectedSemesterId ?? grades?.semesters.at(-1)?.semester_id ?? null;
  const activeSemester = grades?.semesters.find((semester) => semester.semester_id === activeSemesterId);
  const courses = useMemo(() => activeSemester?.courses ?? [], [activeSemester]);

  const targets = useQueries({
    queries: courses.map((course) => {
      const current = marks[course.section_id];
      const a1 = numberOrUndefined(current?.a1 ?? "");
      const a2 = numberOrUndefined(current?.a2 ?? "");
      return {
        queryKey: ["grade-forecast", "targets", course.section_id, a1, a2],
        queryFn: () => forecastApi.targets(course.section_id, a1, a2),
        retry: false,
      };
    }),
  });

  const calculate = useMutation({
    mutationFn: (payload: ForecastInput) => forecastApi.calculate(payload),
    onSuccess: setResult,
  });

  const setMark = (sectionId: number, key: MarkKey, value: string) => {
    setEdited((previous) => ({
      ...previous,
      [sectionId]: { ...(previous[sectionId] ?? initialMarks[sectionId] ?? EMPTY_MARKS), [key]: value },
    }));
    setResult(undefined);
  };

  const payload = useMemo<ForecastInput>(() => ({
    courses: courses.map((course) => {
      const values = marks[course.section_id] ?? { a1: "", a2: "", exam: "" };
      const change: ForecastInput["courses"][number] = { section_id: course.section_id };
      const a1 = numberOrUndefined(values.a1);
      const a2 = numberOrUndefined(values.a2);
      const exam = numberOrUndefined(values.exam);
      if (a1 !== undefined) change.attestation_1 = a1;
      if (a2 !== undefined) change.attestation_2 = a2;
      if (exam !== undefined) change.final_exam = exam;
      return change;
    }),
  }), [courses, marks]);

  const validation = courses.some((course) => {
    const value = marks[course.section_id];
    return value && (
      (value.a1 !== "" && (!Number.isFinite(Number(value.a1)) || Number(value.a1) < 0 || Number(value.a1) > 30)) ||
      (value.a2 !== "" && (!Number.isFinite(Number(value.a2)) || Number(value.a2) < 0 || Number(value.a2) > 30)) ||
      (value.exam !== "" && (!Number.isFinite(Number(value.exam)) || Number(value.exam) < 0 || Number(value.exam) > 40))
    );
  });

  const semesterGpa = activeSemester ? gpaFromCourses(activeSemester.courses, result) : null;
  const cumulativeGpa = result ? result.projected.gpa : (grades?.summary.gpa ?? null);

  const allCourses = (grades?.semesters ?? []).flatMap((semester) => semester.courses);
  const projectedById = new Map<number, ForecastResult["courses"][number]>(
    result?.courses.map((course) => [course.section_id, course] as const) ?? [],
  );
  const gradedCourses = allCourses.map((course) => ({
    credits: course.credits,
    points: projectedById.get(course.section_id)?.projected_grade_points ?? course.grade_points,
  })).filter((course) => course.points !== null && course.points !== undefined);
  const gradedCredits = gradedCourses.reduce((sum, course) => sum + course.credits, 0);
  const currentWeightedPoints = gradedCourses.reduce((sum, course) => sum + course.credits * (course.points ?? 0), 0);
  const plannedCredits = Number(nextCredits);
  const desired = Number(targetGpa);
  const validGoal = targetGpa.trim() !== "" && Number.isFinite(desired) && desired >= 0 && desired <= 4;
  const validCredits = nextCredits.trim() !== "" && Number.isInteger(plannedCredits) && plannedCredits >= 1 && plannedCredits <= 60;
  const requiredNextGpa = validGoal && validCredits
    ? (desired * (gradedCredits + plannedCredits) - currentWeightedPoints) / plannedCredits
    : null;
  const impossibleTarget = requiredNextGpa !== null && (requiredNextGpa > 4 || requiredNextGpa < 0);

  const hasResult = Boolean(result);
  const onCalculate = () => calculate.mutate(payload);
  const reset = () => {
    setEdited({});
    setResult(undefined);
    calculate.reset();
  };

  if (gradesQuery.isPending) {
    return <div className="space-y-5"><Skeleton className="h-10 w-64" /><Skeleton className="h-32 w-full" /><Skeleton className="h-64 w-full" /></div>;
  }

  if (gradesQuery.isError) {
    return (
      <Card>
        <CardContent className="space-y-3 p-6">
          <p className="font-semibold">Could not load your grades</p>
          <p className="text-sm text-destructive">{apiError(gradesQuery.error)}</p>
          <Button variant="outline" onClick={() => void gradesQuery.refetch()}>Try again</Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="GPA calculator"
        description="Plan your marks, project your semester GPA and see what it takes to reach a target average."
      />

      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-slate-950 via-indigo-950 to-violet-900 p-6 text-white shadow-lg md:p-8">
        <div className="absolute -right-10 -top-20 size-64 rounded-full bg-violet-400/20 blur-3xl" />
        <div className="relative grid gap-6 md:grid-cols-[1.3fr_1fr] md:items-center">
          <div>
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs text-indigo-100">
              <Sparkles className="size-3.5" aria-hidden /> Personal academic planner
            </div>
            <h2 className="max-w-xl text-2xl font-semibold tracking-tight md:text-3xl">Your GPA, under your control</h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-indigo-100/80">
              Change the expected marks, see the resulting grades and find the minimum you need on the exam.
              Every calculation is a projection; your real grades are never changed.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-white/15 bg-white/10 p-4 backdrop-blur">
              <p className="text-xs text-indigo-100/70">Current cumulative GPA</p>
              <p className="mt-1 text-3xl font-semibold tabular-nums">{fmt(grades?.summary.gpa)}</p>
              <p className="mt-1 text-[11px] text-indigo-100/70">{gradedCredits} GPA credits counted</p>
            </div>
            <div className="rounded-xl border border-white/15 bg-white/10 p-4 backdrop-blur">
              <p className="text-xs text-indigo-100/70">After this scenario</p>
              <p className="mt-1 text-3xl font-semibold tabular-nums">{fmt(cumulativeGpa)}</p>
              <p className="mt-1 text-[11px] text-indigo-100/70">{hasResult ? "Projection" : "No changes yet"}</p>
            </div>
          </div>
        </div>
      </div>

      {grades?.semesters.length === 0 ? (
        <Card><CardContent className="p-8 text-center">
          <GraduationCap className="text-muted-foreground mx-auto size-9" />
          <p className="mt-3 font-semibold">No registered courses yet</p>
          <p className="text-muted-foreground mt-1 text-sm">Once you have courses and marks, you can build a projection here.</p>
        </CardContent></Card>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Metric label="Semester GPA" value={fmt(semesterGpa ?? activeSemester?.summary.gpa)} hint={hasResult ? "For the chosen scenario" : "From your current marks"} icon={GraduationCap} />
            <Metric label="Cumulative GPA" value={fmt(cumulativeGpa)} hint="Average over all counted semesters" icon={TrendingUp} />
            <Metric label="GPA change" value={result?.gpa_change == null ? "—" : `${result.gpa_change > 0 ? "+" : ""}${fmt(result.gpa_change)}`} hint="Difference from your current GPA" icon={result?.gpa_change && result.gpa_change > 0 ? ArrowUpRight : ArrowDownRight} />
            <Metric label="Credits earned" value={String(result?.projected.credits_earned ?? grades?.summary.credits_earned ?? 0)} hint={`Out of ${result?.projected.credits_taken ?? grades?.summary.credits_taken ?? 0} counted`} icon={CheckCircle2} />
          </div>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(320px,0.85fr)]">
            <section className="min-w-0 space-y-4">
              <Card className="shadow-sm">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <CardTitle className="flex items-center gap-2 text-lg"><Calculator className="size-5 text-primary" /> Grade simulator</CardTitle>
                      <CardDescription className="mt-1">Enter the expected marks for each course. Scale: attestations up to 30, exam up to 40.</CardDescription>
                    </div>
                    <select
                      aria-label="Choose semester"
                      className="h-9 rounded-md border bg-background px-3 text-sm"
                      value={activeSemesterId ?? ""}
                      onChange={(event) => { setSelectedSemesterId(Number(event.target.value)); setResult(undefined); }}
                    >
                      {grades?.semesters.map((semester) => <option key={semester.semester_id} value={semester.semester_id}>{semester.name}</option>)}
                    </select>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {courses.map((course, index) => {
                    const values = marks[course.section_id] ?? EMPTY_MARKS;
                    const target = targets[index]?.data;
                    const targetError = targets[index]?.error;
                    return (
                      <div key={course.section_id} className="rounded-xl border p-4 transition-colors hover:border-primary/30">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="text-xs font-semibold tracking-wide text-primary">{course.course_code} · {course.credits} credits</p>
                            <h3 className="mt-1 font-semibold">{course.course_title}</h3>
                          </div>
                          <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium">
                            {result?.courses.find((item) => item.section_id === course.section_id)?.projected_letter ?? course.letter ?? "In progress"}
                          </span>
                        </div>
                        <div className="mt-4 grid grid-cols-3 gap-3">
                          <MarkField label="Attestation 1" max={30} value={values.a1} onChange={(value) => setMark(course.section_id, "a1", value)} />
                          <MarkField label="Attestation 2" max={30} value={values.a2} onChange={(value) => setMark(course.section_id, "a2", value)} />
                          <MarkField label="Exam" max={40} value={values.exam} onChange={(value) => setMark(course.section_id, "exam", value)} />
                        </div>
                        <p className="mt-2 text-[11px] text-muted-foreground">An empty field keeps the current mark. A mark that has not been entered yet stays empty.</p>
                        <TargetsPanel
                          target={target}
                          loading={targets[index]?.isPending ?? false}
                          error={targetError ? (targetError as Error).message : undefined}
                        />
                        {result?.courses.find((item) => item.section_id === course.section_id) && (
                          <p className="mt-3 text-xs text-muted-foreground">
                            Total: <strong className="text-foreground">{fmt(result.courses.find((item) => item.section_id === course.section_id)?.projected_total)} / 100</strong>
                            {" · "}GPA: <strong className="text-foreground">{fmt(result.courses.find((item) => item.section_id === course.section_id)?.projected_grade_points)}</strong>
                          </p>
                        )}
                      </div>
                    );
                  })}
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Button onClick={onCalculate} disabled={calculate.isPending || validation || courses.length === 0}>
                      {calculate.isPending ? <RefreshCw className="size-4 animate-spin" /> : <Calculator className="size-4" />}
                      Calculate projection
                    </Button>
                    <Button variant="outline" onClick={reset} disabled={calculate.isPending}>
                      <RefreshCw className="size-4" /> Reset
                    </Button>
                    {validation && <span className="text-xs text-destructive">Check the marks: attestations 0–30, exam 0–40.</span>}
                  </div>
                  {calculate.isError && <p role="alert" className="text-sm text-destructive">{apiError(calculate.error)}</p>}
                  {result && <div className="flex items-start gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-3 text-sm">
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" />
                    <p>Projection calculated. The changes only affect this calculation and are not saved to your transcript.</p>
                  </div>}
                </CardContent>
              </Card>
            </section>

            <aside className="space-y-4">
              <Card className="shadow-sm">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-lg"><Target className="size-5 text-primary" /> Cumulative GPA target</CardTitle>
                  <CardDescription>Work out the GPA you need next semester to reach the average you want.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <label className="block space-y-1.5">
                    <span className="text-sm font-medium">Desired overall GPA</span>
                    <Input type="number" min="0" max="4" step="0.01" value={targetGpa} onChange={(event) => setTargetGpa(event.target.value)} />
                  </label>
                  <label className="block space-y-1.5">
                    <span className="text-sm font-medium">Credits next semester</span>
                    <Input type="number" min="1" max="60" step="1" value={nextCredits} onChange={(event) => setNextCredits(event.target.value)} />
                  </label>
                  <div className="rounded-xl bg-primary/5 p-4">
                    <p className="text-muted-foreground text-xs font-medium">GPA needed next semester</p>
                    <p className="mt-1 text-3xl font-semibold tabular-nums">{requiredNextGpa === null || !Number.isFinite(requiredNextGpa) ? "—" : fmt(requiredNextGpa)}</p>
                    <p className="text-muted-foreground mt-1 text-xs">
                      {!validGoal || !validCredits ? "Enter a GPA from 0 to 4 and from 1 to 60 future credits." : impossibleTarget ? (requiredNextGpa > 4 ? "This target cannot be reached in one semester with that many credits." : "Even a GPA of 0 would leave you above your target.") : "Uses the credits of courses already counted in your cumulative GPA."}
                    </p>
                  </div>
                  <div className="flex items-start gap-2 text-xs text-muted-foreground">
                    <Info className="mt-0.5 size-4 shrink-0" />
                    Formula: (target × all credits − current points) ÷ future credits. Only courses with a final grade are counted.
                  </div>
                </CardContent>
              </Card>

              <Card className="shadow-sm">
                <CardHeader className="pb-2">
                  <CardTitle className="flex items-center gap-2 text-base"><CircleHelp className="size-4 text-primary" /> How to use it</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-sm text-muted-foreground">
                  <p>1. Pick a semester and enter the expected marks for each course.</p>
                  <p>2. See the minimum exam mark needed for each letter grade.</p>
                  <p>3. Press “Calculate projection” to see your semester and overall GPA.</p>
                  <p>4. On the right, set a target GPA and future credits to see what next semester requires.</p>
                  <div className="rounded-lg bg-muted/60 p-3 text-xs leading-5">
                    The calculation uses the official grading scale from the server. With fewer than 30 attestation points the exam is not available. Nothing is written to the database.
                  </div>
                </CardContent>
              </Card>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
