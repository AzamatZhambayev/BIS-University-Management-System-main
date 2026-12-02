"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { attendanceQueries, checkIn } from "@/entities/attendance";
import { useApiErrorMessage } from "@/shared/api";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";

/** A student types the 6-digit code the teacher shows in class. */
export function CheckInForm() {
  const t = useTranslations("features.selfCheckIn");
  const tStatus = useTranslations("entities.attendance.status");
  const getMessage = useApiErrorMessage();
  const queryClient = useQueryClient();
  const [code, setCode] = useState("");

  const mutation = useMutation({
    mutationFn: () => checkIn(code),
    onSuccess: async (result) => {
      setCode("");
      toast.success(t("done", { course: result.course_code, status: tStatus(result.status) }));
      await queryClient.invalidateQueries({ queryKey: attendanceQueries.mine().queryKey });
    },
    onError: (error) =>
      toast.error(
        getMessage(error, {
          NO_OPEN_CHECK_IN: t("errors.notOpen"),
          INVALID_CHECK_IN_CODE: t("errors.invalid"),
          TOO_MANY_ATTEMPTS: t("errors.tooMany"),
        }),
      ),
  });

  return (
    <Card className="mb-6 p-4">
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          mutation.mutate();
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="check-in-code">{t("label")}</Label>
          <Input
            id="check-in-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="\d{6}"
            maxLength={6}
            required
            placeholder="000000"
            value={code}
            onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
            className="w-36 font-mono tracking-widest"
          />
        </div>
        <Button type="submit" disabled={mutation.isPending || code.length !== 6}>
          {t("submit")}
        </Button>
      </form>
    </Card>
  );
}
