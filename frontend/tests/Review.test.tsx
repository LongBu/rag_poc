import {act, fireEvent, render, screen} from "@testing-library/react";
import {Review} from "../src/Review";
import {config} from "./fixtures";

const url = "https://github.com/Owner/Repo/pull/1";
const sha = "a".repeat(40);
const finding = {category: "missing_test", severity: "medium", file: "a.py", line: 1, side: "new",
  explanation: "Add coverage", suggestedFix: "Add a test", evidence: "<img src=x>"};
const result = {repository: "Owner/Repo", headSha: sha, number: 1, status: "reviewed", partial: false, reviewedHunks: 0, findings: []};
const fetchReview = jest.fn();

beforeEach(() => {global.fetch = fetchReview; fetchReview.mockReset();});

function open() {
  const view = render(<Review config={config} token="token"/>);
  const input = screen.getByLabelText("GitHub pull request URL");
  const button = screen.getByRole("button", {name: "Review pull request"});
  return {...view, input, button};
}

function request(input: HTMLElement, button: HTMLElement) {
  fireEvent.change(input, {target: {value: url}});
  fireEvent.click(button);
}

function reply(data: unknown) {
  fetchReview.mockResolvedValueOnce({ok: true, json: async () => data});
}

test("shows verified links, partial coverage and literal evidence", async () => {
  const link = `https://github.com/Owner/Repo/blob/${sha}/a.py#L1`;
  reply({...result, partial: true, findings: [
    {...finding, link}, {...finding, file: "b.py", side: "old", line: null},
    {...finding, file: "a b.py", side: "old", line: null, link: `https://github.com/Owner/Repo/blob/${sha}/a%20b.py`},
    {...finding, file: "c.py", link: "javascript:alert(1)"},
  ]});
  const {input, button} = open();
  expect(button).toBeDisabled();
  fireEvent.submit(input.closest("form")!);
  expect(fetchReview).not.toHaveBeenCalled();
  request(input, button);
  expect(screen.getByText("Reviewing pull request…")).toBeInTheDocument();
  expect(input).toBeDisabled();
  fireEvent.submit(input.closest("form")!);
  expect(fetchReview).toHaveBeenCalledTimes(1);
  expect(await screen.findByText("AI-generated findings")).toBeInTheDocument();
  expect(fetchReview).toHaveBeenCalledWith(`${config.apiUrl}/review`, expect.objectContaining({
    body: JSON.stringify({url}), headers: expect.objectContaining({Authorization: "Bearer token"}),
  }));
  expect(screen.getByText(sha)).toBeInTheDocument();
  expect(screen.getByText(/Partial review/)).toBeInTheDocument();
  expect(screen.getByRole("link", {name: "a.py:1 (new side)"})).toHaveAttribute("href", link);
  expect(screen.getByRole("link", {name: "a b.py (file-wide) (old side)"})).toBeInTheDocument();
  expect(screen.queryByRole("link", {name: "c.py:1 (new side)"})).toBeNull();
  expect(screen.getAllByText("<img src=x>")).toHaveLength(4);
  expect(screen.queryByRole("img")).toBeNull();
});

test("keeps URL for retry and distinguishes empty diff from empty findings", async () => {
  fetchReview.mockResolvedValueOnce({ok: false, json: async () => ({error: "Review timed out"})});
  reply({...result, status: "no_changes"});
  reply(result);
  const {input, button} = open();
  request(input, button);
  expect(await screen.findByText("Review timed out")).toBeInTheDocument();
  expect(input).toHaveValue(url);
  fireEvent.click(button);
  expect(await screen.findByText("No changes to review.")).toBeInTheDocument();
  fireEvent.click(button);
  expect(await screen.findByText("No findings identified in the reviewed scope.")).toBeInTheDocument();
});

test.each([
  null, {...result, status: "bad"}, {...result, repository: 3}, {...result, repository: "bad"},
  {...result, number: "1"}, {...result, number: 0}, {...result, headSha: 4}, {...result, headSha: "bad"},
  {...result, partial: "yes"}, {...result, reviewedHunks: null}, {...result, reviewedHunks: -1}, {...result, findings: null}, {...result, findings: Array(11).fill(finding)},
  {...result, findings: [null]}, {...result, findings: [{...finding, file: 3}]},
  {...result, findings: [{...finding, evidence: ""}]}, {...result, findings: [{...finding, side: "bad"}]},
  {...result, findings: [{...finding, line: "1"}]}, {...result, findings: [{...finding, line: 0}]},
  {...result, findings: [{...finding, category: ["bug"]}]}, {...result, findings: [{...finding, category: "bad"}]},
  {...result, findings: [{...finding, severity: []}]}, {...result, findings: [{...finding, severity: "urgent"}]},
  {...result, status: "no_changes", partial: true}, {...result, status: "no_changes", reviewedHunks: 1}, {...result, status: "no_changes", findings: [finding]},
])("rejects malformed review response %#", async payload => {
  reply(payload);
  const {input, button} = open();
  request(input, button);
  expect(await screen.findByText("Invalid review response.")).toBeInTheDocument();
});

test("cancels requests on unmount and drops stale success and failure", async () => {
  for (const ok of [true, false]) {
    let finish!: (value: unknown) => void;
    fetchReview.mockReturnValueOnce(new Promise(resolve => {finish = resolve;}));
    const {input, button, unmount} = open();
    request(input, button);
    const signal = fetchReview.mock.lastCall![1].signal as AbortSignal;
    unmount();
    expect(signal.aborted).toBe(true);
    await act(async () => finish({ok, json: async () => result}));
    expect(screen.queryByText(sha)).toBeNull();
  }
});

test("uses safe fallback when an upstream response is not JSON or rejects with a non-error", async () => {
  fetchReview.mockResolvedValueOnce({ok: false, json: async () => {throw new SyntaxError();}});
  fetchReview.mockRejectedValueOnce("private");
  const {input, button} = open();
  request(input, button);
  expect(await screen.findByText(/Check your sign-in/)).toBeInTheDocument();
  fireEvent.click(button);
  expect(await screen.findByText("Review failed. Try again.")).toBeInTheDocument();
});

test("keeps locations with mismatched or unsafe links as text", async () => {
  const blob = `https://github.com/Owner/Repo/blob/${sha}/`;
  reply({...result, findings: [
    {...finding, file: "different.py", link: blob + "a.py#L1"},
    {...finding, file: "../a.py", link: blob + "../a.py#L1"},
    {...finding, file: "a\\b.py", link: blob + "a\\b.py#L1"},
    {...finding, file: "a!.py", link: blob + "a%21.py#L1"},
  ]});
  const {input, button} = open();
  request(input, button);
  expect(await screen.findByText("AI-generated findings")).toBeInTheDocument();
  expect(screen.getAllByRole("link")).toHaveLength(1);
});
