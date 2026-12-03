import { apiRequest } from "@/shared/api";

export type ForecastInput = {
  courses: {
    section_id: number;
    attestation_1?: number | null;
    attestation_2?: number | null;
    final_exam?: number | null;
  }[];
};

export type ForecastCourse = {
  section_id: number;
  course_code: string;
  course_title: string;
  credits: number;
  changed: boolean;
  current_total: number;
  current_letter: string | null;
  projected_total: number;
  projected_letter: string | null;
  projected_grade_points: number | null;
  projected_admitted: boolean;
};

export type ForecastSummary = {
  credits_taken: number;
  credits_earned: number;
  ects_taken: number;
  ects_earned: number;
  gpa: number | null;
};

export type ForecastResult = {
  current: ForecastSummary;
  projected: ForecastSummary;
  gpa_change: number | null;
  courses: ForecastCourse[];
};

export type SectionTarget = {
  section_id: number;
  course_code: string;
  course_title: string;
  attestation_1: number | null;
  attestation_2: number | null;
  points_before_final: number;
  admitted: boolean;
  hypothetical: boolean;
  options: {
    letter: string;
    grade_points: number;
    traditional: string;
    min_total: number;
    required_final_exam: number | null;
    reachable: boolean;
  }[];
};

export const forecastApi = {
  calculate: (payload: ForecastInput) =>
    apiRequest<ForecastResult>("/students/me/forecast", { method: "POST", json: payload }),
  targets: (sectionId: number, attestation1?: number, attestation2?: number) =>
    apiRequest<SectionTarget>(`/students/me/forecast/sections/${sectionId}`, {
      query: { attestation_1: attestation1, attestation_2: attestation2 },
    }),
};
