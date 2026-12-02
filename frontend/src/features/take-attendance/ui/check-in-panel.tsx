"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { QrCode } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { toast } from "sonner";

import { attendanceQueries, closeCheckIn, openCheckIn } from "@/entities/attendance";
import { useApiErrorMessage } from "@/shared/api";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";

/** While a check-in is open, the code and the sheet refresh this often. */
const POLL_MS = 5000;

/** Lets the teacher project a rotating code that students type in to mark themselves present. */
export function CheckInPanel({ meetingId, date }: { meetingId: number; date: string }) {
  const t = useTranslations("features.takeAttendance.checkIn");
  const format = useFormatter();
  const getMessage = useApiErrorMessage();
  const queryClient = useQueryClient();
  const options = attendanceQueries.checkIn(meetingId, date);
  const session = useQuery({ ...options, refetchInterval: (query) => (query.state.data ? POLL_MS : false) });
  // A second observer on the sheet: TanStack polls it at the shortest interval among observers.
  useQuery({ ...attendanceQueries.sheet(meetingId, date), refetchInterval: session.data ? POLL_MS : false });

  const onError = (error: unknown) => toast.error(getMessage(error));
  const open = useMutation({
    mutationFn: () => openCheckIn(meetingId, date),
    onSuccess: (data) => queryClient.setQueryData(options.queryKey, data),
    onError,
  });
  const close = useMutation({
    mutationFn: () => closeCheckIn(meetingId, date),
    onSuccess: () => queryClient.setQueryData(options.queryKey, null),
    onError,
  });

  const code = session.data;
  return (
    <Card className="mb-4 flex flex-wrap items-center justify-between gap-4 p-4">
      {code ? (
        <>
          <div>
            <p className="text-muted-foreground text-sm">{t("codeLabel")}</p>
            <p className="font-mono text-5xl font-semibold tracking-[0.3em] tabular-nums" aria-live="polite">
              {code.code}
            </p>
            <p className="text-muted-foreground mt-1 text-xs">
              {t("closesAt", { time: format.dateTime(new Date(code.closes_at), { hour: "2-digit", minute: "2-digit" }) })}
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" disabled={open.isPending} onClick={() => open.mutate()}>
              {t("extend")}
            </Button>
            <Button variant="destructive" disabled={close.isPending} onClick={() => close.mutate()}>
              {t("close")}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className="text-muted-foreground text-sm">{t("hint")}</p>
          <Button disabled={open.isPending || session.isPending} onClick={() => open.mutate()}>
            <QrCode aria-hidden />
            {t("open")}
          </Button>
        </>
      )}
    </Card>
  );
}
