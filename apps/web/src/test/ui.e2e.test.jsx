/**
 * Screen-level tests: real pages, real API, real database. Requires the stack
 * to be running (see README, "Running the tests") with the demo users seeded.
 */
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App.jsx";
import { supabase } from "../lib/supabase";

const PASSWORD = "ChangeMe123!";
const wait = { timeout: 10000 };

async function openAs(email, path = "/") {
  cleanup();
  await supabase.auth.signOut();
  localStorage.clear();
  window.history.pushState({}, "", "/login");
  const user = userEvent.setup();
  render(<App />);
  await user.type(await screen.findByLabelText(/email/i), email);
  await user.type(screen.getByLabelText(/password/i), PASSWORD);
  await user.click(screen.getByRole("button", { name: /sign in/i }));
  await waitFor(() => expect(window.location.pathname).not.toBe("/login"), wait);
  if (path !== "/") {
    cleanup();
    window.history.pushState({}, "", path);
    render(<App />);
  }
  return user;
}

beforeEach(() => { window.history.pushState({}, "", "/login"); });

describe("sign in and area separation", () => {
  it("rejects a wrong password", async () => {
    await supabase.auth.signOut();
    const user = userEvent.setup();
    render(<App />);
    await user.type(await screen.findByLabelText(/email/i), "admin@cvts.demo");
    await user.type(screen.getByLabelText(/password/i), "nope-nope");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/wrong email or password/i, {}, wait)).toBeInTheDocument();
  });

  it("administrator lands in the admin area with admin navigation", async () => {
    await openAs("admin@cvts.demo");
    await screen.findByRole("heading", { name: /overview/i }, wait);
    expect(window.location.pathname).toBe("/admin");
    for (const l of ["Users", "Customers", "Groups", "Service catalogue", "SLA policies", "Audit log"])
      expect(screen.getAllByText(l).length).toBeGreaterThan(0);
  });

  it("agent lands in the agent area and is bounced out of /admin", async () => {
    await openAs("agent@cvts.demo", "/admin/users");
    await screen.findByText(/hello, jordan/i, {}, wait);
    expect(window.location.pathname).toBe("/agent");
    expect(screen.queryByText("Audit log")).not.toBeInTheDocument();
  });

  it("customer lands in the portal and is bounced out of staff areas", async () => {
    await openAs("customer@cvts.demo", "/agent/tickets");
    await screen.findByText(/how can we help/i, {}, wait);
    expect(window.location.pathname).toBe("/portal");
    expect(screen.queryByText("SLA policies")).not.toBeInTheDocument();
  });
});

describe("admin screens", () => {
  it("lists users with their roles and the service catalogue", async () => {
    await openAs("admin@cvts.demo", "/admin/users");
    await screen.findByText("Jordan Davis", {}, wait);
    expect(screen.getByText("agent@cvts.demo")).toBeInTheDocument();
    expect(screen.getAllByText(/customer manager/i).length).toBeGreaterThan(0);

    cleanup();
    window.history.pushState({}, "", "/admin/catalogue");
    render(<App />);
    await screen.findByText("New laptop", {}, wait);
    expect(screen.getByText("VPN access")).toBeInTheDocument();
  });

  it("creates a customer user from the Users screen", async () => {
    const user = await openAs("admin@cvts.demo", "/admin/users");
    await screen.findByText("Jordan Davis", {}, wait);
    await user.click(screen.getByRole("button", { name: /new user/i }));
    await user.click(await screen.findByRole("button", { name: /customer user/i }));
    const name = `Ui Tester ${Date.now()}`;
    await user.type(screen.getByLabelText(/full name/i), name);
    await user.type(screen.getByLabelText(/^email/i), `ui${Date.now()}@northstar.example`);
    await user.type(screen.getByLabelText(/temporary password/i), "Passw0rd!x");
    await user.selectOptions(screen.getByLabelText(/customer organisation/i), "Northstar Health");
    await user.click(screen.getByRole("button", { name: /create user/i }));
    expect(await screen.findByText(name, {}, wait)).toBeInTheDocument();
  });
});

describe("agent screens", () => {
  it("shows the ticket queue, filters it, and opens a ticket", async () => {
    const user = await openAs("agent@cvts.demo", "/agent/tickets");
    await screen.findByText("Unable to connect to the company VPN", {}, wait);
    await user.type(screen.getByPlaceholderText(/search/i), "scanners");
    await waitFor(() => expect(screen.queryByText("Unable to connect to the company VPN")).not.toBeInTheDocument(), wait);
    await user.click(await screen.findByText("Warehouse scanners offline", {}, wait));
    await screen.findByRole("heading", { name: "Warehouse scanners offline" }, wait);
    expect(screen.getByRole("button", { name: /start \/ resume work/i })).toBeInTheDocument();
    expect(screen.getByText(/resolve/i, { selector: "span" })).toBeInTheDocument();   // SLA badge
  });
});

describe("a service request from customer to closure", () => {
  it("runs through submit, approval, fulfilment and close across the three roles", async () => {
    // 1. customer submits
    let user = await openAs("customer@cvts.demo", "/portal");
    await user.click(await screen.findByText("Software install", {}, wait));
    await user.type(await screen.findByLabelText(/software name/i), "Figma");
    await user.type(screen.getByLabelText(/business justification/i), "Design reviews");
    await user.click(screen.getByRole("button", { name: /submit request/i }));
    await screen.findByRole("heading", { name: "Software install: Figma" }, wait);
    const path = window.location.pathname;
    expect(path).toMatch(/^\/portal\/requests\//);
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();

    // 2. agent sends it for approval, but cannot approve it
    user = await openAs("agent@cvts.demo", path.replace("/portal", "/agent"));
    await screen.findByRole("heading", { name: "Software install: Figma" }, wait);
    await user.click(screen.getByRole("button", { name: /send for approval/i }));
    await screen.findByText(/waiting for an administrator or group lead/i, {}, wait);
    expect(screen.queryByRole("button", { name: /^approve$/i })).not.toBeInTheDocument();

    // 3. admin approves
    user = await openAs("admin@cvts.demo", path.replace("/portal", "/agent"));
    await user.click(await screen.findByRole("button", { name: /approve/i }, wait));
    await screen.findByText(/approved by ada admin/i, {}, wait);

    // 4. agent fulfils: tasks gate completion, then close
    user = await openAs("agent@cvts.demo", path.replace("/portal", "/agent"));
    await user.click(await screen.findByRole("button", { name: /start fulfilment/i }, wait));
    const fulfilled = await screen.findByRole("button", { name: /mark fulfilled/i }, wait);
    expect(fulfilled).toBeDisabled();
    for (const box of screen.getAllByRole("checkbox")) {
      await user.click(box);
      await waitFor(() => expect(box).toBeChecked(), wait);
    }
    await waitFor(() => expect(screen.getByRole("button", { name: /mark fulfilled/i })).toBeEnabled(), wait);
    await user.click(screen.getByRole("button", { name: /mark fulfilled/i }));
    await user.click(await screen.findByRole("button", { name: /close request/i }, wait));
    await waitFor(() => expect(screen.getAllByText("Closed").length).toBeGreaterThan(0), wait);
  });
});
