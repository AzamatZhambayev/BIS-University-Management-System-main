import { queryOptions } from "@tanstack/react-query";

import { apiRequest, components } from "@/shared/api";

export type AttendanceStatus = components["schemas"]["AttendanceRecord"]["status"];
export type ClassSession = components["schemas"]["ClassOut"];
export type AttendanceSheet = components["schemas"]["AttendanceSheet"];
export type AttendanceInput = components["schemas"]["AttendanceInput"];
export type CourseAttendance = components["schemas"]["CourseAttendance"];
export type StudentAttendance = components["schemas"]["StudentAttendance"];
export type CheckInCode = components["schemas"]["CheckInCode"];
export type CheckInResult = components["schemas"]["CheckInResult"];

export const ATTENDANCE_STATUSES = ["PRESENT", "LATE", "ABSENT"] as const satisfies readonly AttendanceStatus[];

export const attendanceQueries = {
  all: ["attendance"] as const,
  /** The signed-in teacher's classes on a date (YYYY-MM-DD). */
  classes: (date: string) =>
    queryOptions({
      queryKey: ["attendance", "classes", date],
      queryFn: ({ signal }) => apiRequest<ClassSession[]>("/attendance/classes", { query: { date }, signal }),
    }),
  sheet: (meetingId: number, date: string) =>
    queryOptions({
      queryKey: ["attendance", "classes", date, meetingId],
      queryFn: ({ signal }) => apiRequest<AttendanceSheet>(`/attendance/classes/${meetingId}`, { query: { date }, signal }),
    }),
  /** The open self check-in for a class, or null; the code rotates every 30 s. */
  checkIn: (meetingId: number, date: string) =>
    queryOptions({
      queryKey: ["attendance", "classes", date, meetingId, "check-in"],
      queryFn: ({ signal }) => apiRequest<CheckInCode | null>(`/attendance/classes/${meetingId}/check-in`, { query: { date }, signal }),
    }),
  mine: () => queryOptions({ queryKey: ["attendance", "me"], queryFn: ({ signal }) => apiRequest<StudentAttendance>("/students/me/attendance", { signal }) }),
};

export const saveAttendance = (meetingId: number, date: string, json: AttendanceInput[]) =>
  apiRequest<AttendanceSheet>(`/attendance/classes/${meetingId}`, { method: "PATCH", query: { date }, json });

export const openCheckIn = (meetingId: number, date: string, minutes = 10) =>
  apiRequest<CheckInCode>(`/attendance/classes/${meetingId}/check-in`, { method: "POST", query: { date }, json: { minutes } });

export const closeCheckIn = (meetingId: number, date: string) =>
  apiRequest<{ message: string }>(`/attendance/classes/${meetingId}/check-in`, { method: "DELETE", query: { date } });

export const checkIn = (code: string) => apiRequest<CheckInResult>("/students/me/attendance/check-in", { method: "POST", json: { code } });
