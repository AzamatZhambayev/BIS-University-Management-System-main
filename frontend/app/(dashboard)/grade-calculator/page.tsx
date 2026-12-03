import type { Metadata } from "next";

import { requireUser } from "@/entities/user/server";
import { GradeForecastPage } from "@/features/grade-forecast";
import { ForbiddenPage } from "@/pages/forbidden";

export const metadata: Metadata = { title: "GPA calculator" };

export default async function Page() {
  const user = await requireUser();
  return user.role === "STUDENT" ? <GradeForecastPage /> : <ForbiddenPage />;
}
