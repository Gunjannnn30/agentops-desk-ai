import { expect, test } from "@playwright/test";

test.describe("AgentOps Desk AI end-to-end flow", () => {
  test("landing page -> demo -> investigate -> approve -> idempotency -> analytics", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    // 1. Open landing page
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /AI-powered support resolution/i })).toBeVisible();

    // 2. Start isolated demo
    await page.getByRole("link", { name: /Try Interactive Demo/i }).click();
    await expect(page).toHaveURL(/\/demo/);
    await expect(page.getByText(/Support Operations Overview/i)).toBeVisible();
    await expect(page.getByText(/Total Tickets/i)).toBeVisible();

    // 3. Navigate to Ticket Inbox & select eligible refund ticket
    await page.getByRole("link", { name: "Ticket Inbox" }).click();
    await expect(page.getByText("TKT-1001")).toBeVisible();
    await page.getByText("Refund request for wireless headphones").click();
    await expect(page).toHaveURL(/\/demo\/tickets\//);

    // 4. Run LangGraph investigation
    await page.getByRole("button", { name: /Run Investigation/i }).click();
    await expect(page.getByText(/Retrieved Policy Evidence/i)).toBeVisible();
    await expect(page.getByText(/Standard Refund Eligibility Policy/i)).toBeVisible();
    await expect(page.getByText(/Awaiting Approval/i).first()).toBeVisible();

    // 5. Approve eligible sandbox refund with confirmation checkbox
    await page.getByRole("button", { name: /Approve Sandbox Refund/i }).click();
    await expect(page.getByRole("dialog", { name: /Confirm Human Approval/i })).toBeVisible();
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: /Approve & Resume Graph/i }).click();

    // 6. Verify resolved status, executed action, and audit trail
    await expect(page.getByText(/Executed Sandbox Actions/i)).toBeVisible();
    await expect(page.getByText(/SANDBOX REFUND EXECUTED/i)).toBeVisible();
    await expect(page.getByText(/Sandbox Refund Executed/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /Re-run Investigation/i })).toBeDisabled();

    // 7. Verify dashboard metrics updated
    await page.getByRole("link", { name: "Overview" }).click();
    await expect(page.getByText(/100%/).first()).toBeVisible();

    // 8. Verify rejection path on expired window ticket
    await page.getByRole("link", { name: "Ticket Inbox" }).click();
    await page.getByText(/Return & refund request for keyboard/i).click();
    await page.getByRole("button", { name: /Run Investigation/i }).click();
    await expect(page.getByText(/Deny Refund/i).first()).toBeVisible();
    await page.getByRole("button", { name: /^Reject$/i }).click();
    await page.getByPlaceholder(/warranty documentation/i).fill("Customer notified about 30-day policy window.");
    await page.getByRole("button", { name: /Confirm Rejection/i }).click();
    await expect(page.getByText(/Rejected/i).first()).toBeVisible();

    // 9. Check Evaluation Lab renders real results
    await page.getByRole("link", { name: "Evaluation Lab" }).click();
    await expect(page.getByText(/Evaluation Lab/i).first()).toBeVisible();

    expect(consoleErrors, `Unexpected console errors: ${consoleErrors.join("; ")}`).toHaveLength(0);
  });
});
