/**
 * Тесты страницы «GPA calculator» (frontend).
 *
 * Как это работает: страница рендерится в тестовом браузере (jsdom), а запросы к серверу
 * подменяются заготовленными ответами (stubApi), поэтому backend и база не нужны.
 * Тест «нажимает кнопки» и вводит текст как пользователь, а затем проверяет, что
 * на экране появились нужные тексты и что на сервер ушёл правильный запрос.
 *
 * Ниже: grades() — ответ сервера с оценками студента, target — «сколько баллов нужно на
 * экзамене», forecast — результат расчёта прогноза. Все три — фальшивые данные для тестов.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { apiError, renderWithClient, stubApi } from "../../../../tests/utils";

import { GradeForecastPage } from "./grade-forecast-page";

const course = (overrides: Record<string, unknown> = {}) => ({
  section_id: 11,
  course_code: "CS101",
  course_title: "Programming",
  credits: 3,
  ects: 5,
  attestation_1: 25.5,
  attestation_2: 27,
  final_exam: 35,
  total: 87.5,
  admitted: true,
  letter: "B+",
  grade_points: 3.33,
  traditional: "Good",
  ...overrides,
});

const summary = (overrides: Record<string, unknown> = {}) => ({
  credits_taken: 3,
  credits_earned: 3,
  ects_taken: 5,
  ects_earned: 5,
  gpa: 3.33,
  ...overrides,
});

const semester = (id: number, name: string, courses = [course()]) => ({
  semester_id: id,
  name,
  start_date: `202${id}-09-01`,
  courses,
  summary: summary(),
});

const grades = (semesters = [semester(6, "Fall 2026")], overall = summary()) => ({ semesters, summary: overall });

const target = {
  section_id: 11,
  course_code: "CS101",
  course_title: "Programming",
  attestation_1: 25.5,
  attestation_2: 27,
  points_before_final: 52.5,
  admitted: true,
  hypothetical: false,
  options: [
    { letter: "A", grade_points: 4, traditional: "Excellent", min_total: 95, required_final_exam: null, reachable: false },
    { letter: "B", grade_points: 3, traditional: "Good", min_total: 80, required_final_exam: 27.5, reachable: true },
    { letter: "D", grade_points: 1, traditional: "Satisfactory", min_total: 50, required_final_exam: 0, reachable: true },
  ],
};

const forecast = {
  current: summary(),
  projected: summary({ gpa: 3.67 }),
  gpa_change: 0.34,
  courses: [
    {
      section_id: 11,
      course_code: "CS101",
      course_title: "Programming",
      credits: 3,
      changed: true,
      current_total: 87.5,
      current_letter: "B+",
      projected_total: 92.5,
      projected_letter: "A-",
      projected_grade_points: 3.67,
      projected_admitted: true,
    },
  ],
};

const GRADES = "GET /api/proxy/students/me/grades";
const TARGETS = "GET /api/proxy/students/me/forecast/sections/11";
const FORECAST = "POST /api/proxy/students/me/forecast";

async function openPage(routes: Record<string, unknown | (() => Response)> = {}) {
  const fetchMock = stubApi({ [GRADES]: grades(), [TARGETS]: target, [FORECAST]: forecast, ...routes });
  renderWithClient(<GradeForecastPage />);
  return fetchMock;
}

const markInput = (label: RegExp) => screen.getByLabelText(label) as HTMLInputElement;
const forecastRequests = (fetchMock: ReturnType<typeof stubApi>) =>
  fetchMock.mock.calls.filter(([url, init]) => String(url).endsWith("/students/me/forecast") && init?.method === "POST");

describe("GradeForecastPage", () => {
  // Страница загрузилась: видны курс, его кредиты, текущий GPA (3.33) и баллы студента
    // в полях ввода (аттестация 1 = 25.5, экзамен = 35).
  it("shows the current GPA and the courses of the latest semester", async () => {
    await openPage();
    expect(await screen.findByText("Programming")).toBeInTheDocument();
    expect(screen.getByText(/CS101 · 3 credits/)).toBeInTheDocument();
    expect(screen.getAllByText("3.33").length).toBeGreaterThan(0);
    expect(markInput(/^Attestation 1/).value).toBe("25.5");
    expect(markInput(/^Exam/).value).toBe("35");
  });

  // У студента нет курсов: вместо калькулятора показывается сообщение «No registered
    // courses yet», а кнопки расчёта нет.
  it("shows an empty state when the student has no courses", async () => {
    await openPage({ [GRADES]: grades([], summary({ credits_taken: 0, credits_earned: 0, ects_taken: 0, ects_earned: 0, gpa: null })) });
    expect(await screen.findByText("No registered courses yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Calculate projection/ })).toBeNull();
  });

  // Сервер ответил ошибкой (503): страница показывает причину и кнопку «Try again».
    // После нажатия запрос повторяется, и на этот раз данные загружаются.
  it("shows the backend's reason when grades cannot be loaded and retries", async () => {
    let attempts = 0;
    await openPage({
      [GRADES]: () => (++attempts === 1 ? apiError(503, "DATABASE_UNAVAILABLE", "Database request failed; retry later.") : Response.json(grades())),
    });
    expect(await screen.findByText("Could not load your grades")).toBeInTheDocument();
    expect(screen.getByText(/Database request failed/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Programming")).toBeInTheDocument();
  });

  // Панель целей: показано «Admitted to the exam» (допуск есть) и сколько баллов нужно
    // на экзамене для оценки B (27.50).
  it("lists the exam mark needed for each letter and the admission status", async () => {
    await openPage();
    expect(await screen.findByText("Admitted to the exam")).toBeInTheDocument();
    expect(await screen.findByText("27.50")).toBeInTheDocument(); // B needs 27.5 on the exam
    expect(screen.getByText("Exam mark needed")).toBeInTheDocument();
  });

  // Если аттестации меньше 30 баллов, показывается предупреждение «Not admitted (30+ needed)».
  it("warns when the student is not admitted to the exam", async () => {
    await openPage({ [TARGETS]: { ...target, admitted: false, points_before_final: 20, options: target.options.map((o) => ({ ...o, reachable: false, required_final_exam: null })) } });
    expect(await screen.findByText("Not admitted (30+ needed)")).toBeInTheDocument();
  });

  // Студент меняет балл экзамена на 40 и жмёт «Calculate projection». Проверяем, что на сервер
    // ушёл правильный запрос (section_id и баллы), а на экране появились новый GPA (3.67),
    // изменение (+0.34) и итог по курсу (92.50 / 100).
  it("sends only the edited marks and shows the projected GPA", async () => {
    const fetchMock = await openPage();
    await screen.findByText("Programming");
    await userEvent.clear(markInput(/^Exam/));
    await userEvent.type(markInput(/^Exam/), "40");
    await userEvent.click(screen.getByRole("button", { name: /Calculate projection/ }));

    expect(await screen.findByText(/Projection calculated/)).toBeInTheDocument();
    const [, init] = forecastRequests(fetchMock)[0];
    expect(JSON.parse(String(init?.body))).toEqual({
      courses: [{ section_id: 11, attestation_1: 25.5, attestation_2: 27, final_exam: 40 }],
    });
    expect(screen.getByText("+0.34")).toBeInTheDocument();
    expect(screen.getAllByText("3.67").length).toBeGreaterThan(0);
    expect(screen.getByText(/92\.50 \/ 100/)).toBeInTheDocument();
  });

  // Балл вне диапазона (экзамен 41 > 40, аттестация 31 > 30): кнопка расчёта отключается,
    // показывается подсказка «Check the marks», и запрос на сервер не отправляется.
  it("blocks the calculation when a mark is outside its range", async () => {
    const fetchMock = await openPage();
    await screen.findByText("Programming");
    await userEvent.clear(markInput(/^Exam/));
    await userEvent.type(markInput(/^Exam/), "41");
    expect(screen.getByText(/Check the marks/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Calculate projection/ })).toBeDisabled();
    await userEvent.clear(markInput(/^Attestation 1/));
    await userEvent.type(markInput(/^Attestation 1/), "31");
    expect(screen.getByRole("button", { name: /Calculate projection/ })).toBeDisabled();
    expect(forecastRequests(fetchMock)).toHaveLength(0);
  });

  // Сервер отклонил расчёт (404, не записан на курс): пользователь видит переведённый
  // текст ошибки по её коду (errors.NOT_ENROLLED в messages/en.json).
  it("shows the backend error when the projection fails", async () => {
    await openPage({ [FORECAST]: () => apiError(404, "NOT_ENROLLED", "You are not enrolled in this section.") });
    await screen.findByText("Programming");
    await userEvent.click(screen.getByRole("button", { name: /Calculate projection/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not enrolled in this section.");
  });

  // Кнопка «Reset»: возвращает настоящие баллы из транскрипта (экзамен снова 35)
    // и убирает сообщение о выполненном прогнозе.
  it("restores the real marks and clears the projection on reset", async () => {
    await openPage();
    await screen.findByText("Programming");
    await userEvent.clear(markInput(/^Exam/));
    await userEvent.type(markInput(/^Exam/), "40");
    await userEvent.click(screen.getByRole("button", { name: /Calculate projection/ }));
    await screen.findByText(/Projection calculated/);

    await userEvent.click(screen.getByRole("button", { name: /Reset/ }));
    await waitFor(() => expect(markInput(/^Exam/).value).toBe("35"));
    expect(screen.queryByText(/Projection calculated/)).toBeNull();
  });

  // Калькулятор цели: при желаемом GPA 3.50 и 30 кредитах на следующий семестр нужен GPA 3.52.
    // Формула: (3.50 * (3 + 30) - 3 * 3.33) / 30. Если цель недостижима (GPA 4.0 при
    // 1 кредите), показывается сообщение «cannot be reached».
  it("computes the GPA needed next semester for a target", async () => {
    await openPage();
    await screen.findByText("Programming");
    // (3.50 * (3 + 30) - 3 * 3.33) / 30 = 3.517
    expect(screen.getByText("3.52")).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText("Desired overall GPA"));
    await userEvent.type(screen.getByLabelText("Desired overall GPA"), "4");
    await userEvent.clear(screen.getByLabelText("Credits next semester"));
    await userEvent.type(screen.getByLabelText("Credits next semester"), "1");
    expect(screen.getByText(/cannot be reached in one semester/)).toBeInTheDocument();
  });

  // Неверная цель (GPA 5, а максимум 4): вместо числа показывается подсказка «Enter a GPA
    // from 0 to 4».
  it("asks for valid target values instead of a number", async () => {
    await openPage();
    await screen.findByText("Programming");
    await userEvent.clear(screen.getByLabelText("Desired overall GPA"));
    await userEvent.type(screen.getByLabelText("Desired overall GPA"), "5");
    expect(screen.getByText(/Enter a GPA from 0 to 4/)).toBeInTheDocument();
  });

  // Два семестра: по умолчанию открыт последний (Programming), после выбора другого
    // в списке показываются его курсы (Calculus), а прежние исчезают.
  it("switches between semesters", async () => {
    const earlier = semester(5, "Spring 2026", [course({ section_id: 12, course_code: "MA201", course_title: "Calculus" })]);
    const latest = semester(6, "Fall 2026");
    await openPage({
      [GRADES]: grades([earlier, latest]),
      "GET /api/proxy/students/me/forecast/sections/12": { ...target, section_id: 12, course_code: "MA201", course_title: "Calculus" },
    });
    expect(await screen.findByText("Programming")).toBeInTheDocument(); // latest semester first
    expect(screen.queryByText("Calculus")).toBeNull();

    await userEvent.selectOptions(screen.getByLabelText("Choose semester"), "5");
    expect(await screen.findByText("Calculus")).toBeInTheDocument();
    expect(screen.queryByText("Programming")).toBeNull();
    expect(within(screen.getByLabelText("Choose semester")).getAllByRole("option")).toHaveLength(2);
  });
});
