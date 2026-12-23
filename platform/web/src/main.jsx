import { StaffNotifications } from "./Notifications";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/dm-sans";
import {
  LayoutDashboard,
  ArrowLeftRight,
  BriefcaseBusiness,
  Network,
  Activity,
  ChartNoAxesCombined,
  Users,
  ContactRound,
  ScrollText,
  CalendarDays,
  Plus,
  Menu,
  Bell,
  ChevronDown,
  ChevronRight,
  LogOut,
  RefreshCw,
  ArrowRight,
  FlaskConical,
  PanelLeft,
  Download,
  FileUp,
  Inbox,
  Landmark,
} from "lucide-react";
import {
  Listing,
  ActionButton,
  api,
  Dialog,
  Select,
  active,
  initials,
  titleRole,
  tx,
  when,
  Pager,
} from "./base";
import { Overview } from "./Charts";
import { Simulator, Review, NetworkPage, Bursts } from "./Review";
import { Customers } from "./Customers";
import { History, Theme, ImportFile } from "./Portal";
import { Evaluation } from "./Metrics";
import { Login, portalFor } from "./Access";
import "./style.css";
import "./theme.css";
import { Queue } from "./Tickets";
import "./tickets.css";
import "./care.css";
import "./dashboard.css";
import "./payments.css";
import { Desk, Greeting, Skeleton } from "./Care";
try {
  document.documentElement.dataset.theme =
    localStorage.getItem("sentinel-theme") === "dark" ? "dark" : "light";
} catch {}

const nav = {
  Overview: LayoutDashboard,
  Customers: ContactRound,
  Transactions: ArrowLeftRight,
  Cases: BriefcaseBusiness,
  "Customer tickets": Inbox,
  "Manager review": Inbox,
  "Import data": FileUp,
  "Network intelligence": Network,
  "Burst analysis": Activity,
  "Model evaluation": ChartNoAxesCombined,
  "User access": Users,
  "Audit log": ScrollText,
};
const descriptions = {
  Overview: "Monitor transactions, risk signals and investigation activity.",
  Transactions:
    "Search scored transactions and inspect the evidence behind each result.",
  "Customer tickets":
    "Review customer reports, verification replies and security issues.",
  Cases: "Investigate payments, review decisions and track referrals.",
  "Manager review":
    "Review Critical referrals and appeals, or revisit completed decisions.",
  Customers:
    "Compare recent activity with each customer’s payment history over the last 30 days.",
  "Import data":
    "Validate a transaction file before adding it to the synthetic ledger.",
  "Network intelligence":
    "Explore device, IP and beneficiary links in the synthetic reference network.",
  "Burst analysis":
    "Compare repeated or varying transfers against a customer’s usual behavior.",
  "Model evaluation":
    "Six-factor risk engine · Synthetic holdout · Referral threshold ≥ 70",
  "User access":
    "Manage sign-in permissions. Any change revokes the selected user’s sessions.",
  "Audit log": "Review recorded activity in chronological order, newest first.",
};
function Brand() {
  return (
    <div className="brand">
      <svg
        width="35"
        height="40"
        viewBox="0 0 36 40"
        fill="none"
        aria-hidden="true"
      >
        <path d="M18 1 34 7V18Q34 30 18 39Q2 30 2 18V7Z" fill="#507cfc" />
        <path d="M18 1 2 7V18Q2 30 18 39Z" fill="#3059db" />
        <path
          d="M8 19h6l3-8 4 15 3-8h5"
          stroke="white"
          strokeWidth="2.5"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      </svg>
      Sentinel
    </div>
  );
}
function Admin({ page, data, refresh }) {
  const [p, P] = useState(0),
    [who, W] = useState(null),
    [err, E] = useState("");
  if (page === "User access")
    return (
      <section className="panel pad stack">
        {data.map((u) => (
          <div className="row userrow" key={u.username}>
            <div>
              <b>
                {u.name} · {u.username}
              </b>
              <small>
                {titleRole[u.role]} · {u.active ? "Active" : "Disabled"}
              </small>
            </div>
            {u.role !== "admin" && (
              <button className="outline" onClick={() => W(u)}>
                {u.active ? "Disable" : "Enable"} access
              </button>
            )}
          </div>
        ))}
        {who && (
          <Dialog title="Confirm access change" close={() => W(null)}>
            <div className="form stack">
              <p>
                {who.active ? "Disable" : "Enable"} access for {who.name}?
                Existing sessions will end.
              </p>
              <ActionButton
                className="primary"
                onClick={async () => {
                  try {
                    await api("users/" + who.username, { active: !who.active });
                    W(null);
                    refresh();
                  } catch (e) {
                    E(e.message);
                  }
                }}
              >
                Confirm
              </ActionButton>
              {err && <p role="alert">{err}</p>}
            </div>
          </Dialog>
        )}
      </section>
    );
  return (
    <section className="panel">
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {["Time (IST)", "Actor", "Action", "Reference", "Note"].map(
                (l) => (
                  <th key={l}>{l}</th>
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {data.slice(p * 10, p * 10 + 10).map((a) => (
              <tr key={a.id}>
                <td>{when(a.ts)}</td>
                <td>{a.actor}</td>
                <td>{a.action}</td>
                <td>{a.event_id ? tx(a.event_id) : "—"}</td>
                <td className="wrap">{a.note || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager n={data.length} page={p} setPage={P} />
    </section>
  );
}
function Workspace({ user, onLogin, bundle }) {
  const generation = React.useRef(0);
  const [page, setPage] = useState(
      { manager: "Overview", analyst: "Transactions", admin: "User access" }[
        user.role
      ],
    ),
    [modal, M] = useState(""),
    [events, V] = useState(null),
    [profiles, U] = useState({}),
    [days, D] = useState("7"),
    [now, Y] = useState(Date.now() / 1000),
    [filter, F] = useState(""),
    [error, E] = useState(""),
    [menu, L] = useState(false),
    [extra, J] = useState({}),
    [busy, B] = useState(false),
    [loaded, Z] = useState(false);
  const { role, name } = user,
    manager = role === "manager",
    admin = role === "admin",
    analyst = role === "analyst";
  const groups = [
    ...(admin ? [["Administration", ["User access", "Audit log"]]] : []),
    [
      "Workspace",
      [
        ...(manager ? ["Overview"] : []),
        "Transactions",
        "Customers",
        "Cases",
        "Customer tickets",
        ...(manager ? ["Manager review"] : []),
        ...(analyst ? ["Import data"] : []),
      ],
    ],
    [
      "Intelligence",
      [
        ...(manager ? ["Model evaluation"] : []),
        "Network intelligence",
        "Burst analysis",
      ],
    ],
  ];
  const paths = {
    "User access": "users",
    "Customer tickets": "concerns",
    "Manager review": "reviews/completed",
    "Audit log": "audit",
    "Model evaluation": "evaluation",
  };
  async function refresh() {
    const id = ++generation.current;
    B(true);
    E("");
    try {
      const [rows, info, more] = await Promise.all([
        api("events"),
        [
          "Customers",
          "Burst analysis",
          "Transactions",
          "Overview",
          "Cases",
        ].includes(page)
          ? api("profiles")
          : Promise.resolve(profiles),
        paths[page] ? api(paths[page]) : null,
      ]);
      if (id !== generation.current) return;
      V(rows);
      U(info);
      Y(Date.now() / 1000);
      J((prev) => ({ ...prev, [page]: more }));
      Z(true);
      return rows;
    } catch (e) {
      if (id === generation.current) E(e.message);
    } finally {
      if (id === generation.current) B(false);
    }
  }
  useEffect(() => {
    refresh();
    return () => {
      generation.current++;
    };
  }, [page]);
  useEffect(() => {
    const h = (e) => {
      if (e.key === "Escape") L(false);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  function go(p, f = "") {
    if (p !== page) Z(false);
    setPage(p);
    F(f);
    L(false);
    M("");
    window.scrollTo(0, 0);
  }
  const scoped = (events || []).filter((e) => e.ts > now - 86400 * +days),
    openCases = scoped.filter(active);
  const queue = (events || [])
    .filter((e) => e.ticket_id && e.score >= 90)
    .sort((a, b) => a.sent_at - b.sent_at || a.ticket_id - b.ticket_id);
  useEffect(() => {
    if (
      !manager &&
      !["Cases", "Transactions", "Customer tickets"].includes(page)
    )
      return;
    const update = async () => {
      const id = generation.current;
      if (document.hidden) return;
      try {
        if (page === "Customer tickets" || page === "Manager review") {
          const items = await api(paths[page]);
          if (id === generation.current)
            J((prev) => ({ ...prev, [page]: items }));
          if (page === "Customer tickets" && !manager) return;
        }
        const rows = await api("events");
        if (id === generation.current) {
          V(rows);
          Y(Date.now() / 1000);
        }
      } catch (e) {
        if (id === generation.current) E(e.message);
      }
    };
    const timer = setInterval(
      update,
      !admin && ["Manager review", "Customer tickets", "Cases"].includes(page)
        ? 3000
        : 12000,
    );
    window.addEventListener("focus", update);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", update);
    };
  }, [manager, page]);
  const detailId = React.useRef(0);
  async function open(e) {
    const id = ++detailId.current;
    try {
      M((prev) => (prev?.id === e.id ? prev : "opening"));
      const result = await api("events/" + e.id);
      if (id === detailId.current) M(result);
    } catch (err) {
      M("");
      E(err.message);
    }
  }
  async function done(id) {
    await refresh();
    await open({ id });
  }
  const timeView = ["Overview", "Transactions", "Cases"].includes(page);
  return (
    <div className="shell">
      {menu && (
        <button
          className="shade"
          aria-label="Close navigation"
          onClick={() => L(false)}
        />
      )}
      <aside className={menu ? "shown" : ""}>
        <Brand />
        <div className="navwrap">
          {groups.map(([group, items]) => (
            <nav key={group} aria-label={group}>
              <small>{group}</small>
              {items.map((item) => {
                const Icon = nav[item];
                return (
                  <button
                    key={item}
                    aria-label={item}
                    aria-current={page === item ? "page" : undefined}
                    onClick={() => go(item)}
                  >
                    <Icon size={19} />
                    {item}
                    {item === "Manager review" && queue.length > 0 && (
                      <span aria-label={queue.length + " waiting"}>
                        {queue.length}
                      </span>
                    )}
                    {item === "Cases" && !!openCases.length && (
                      <span>{openCases.length}</span>
                    )}
                  </button>
                );
              })}
            </nav>
          ))}
        </div>
        <div className="sidebottom">
          {bundle && admin && (
            <a className="switch download" href="/api/project.zip" download>
              <Download size={17} />
              Download project
            </a>
          )}
          <div className="lab">
            <FlaskConical size={18} />
            <div>
              <b>Synthetic data</b>
              <small>Demonstration only</small>
            </div>
          </div>
        </div>
      </aside>
      <div className="body">
        <header>
          <button
            aria-label="Menu"
            className="icon mobile"
            onClick={() => L(true)}
          >
            <Menu />
          </button>
          <div className="crumb">
            <PanelLeft size={18} />
            <span />
            {titleRole[role]} portal <ChevronRight size={15} />
            <b>{page}</b>
          </div>
          <div className="topRight">
            <Theme />
            <span className="online">
              <i />
              {error ? "Sync error" : busy ? "Updating" : "System online"}
            </span>
            <button
              className={"icon refresh " + (busy ? "spin" : "")}
              aria-label="Refresh data"
              title="Refresh data"
              onClick={refresh}
              aria-busy={busy}
              disabled={busy}
            >
              <RefreshCw size={17} />
            </button>
            <button
              className="icon bell"
              aria-label="Notifications"
              onClick={() => M("alerts")}
            >
              <Bell size={19} />
              {(openCases.length > 0 || (manager && queue.length > 0)) && <i />}
            </button>
            <button
              className="profile"
              aria-label="Account menu"
              onClick={() => M("profile")}
            >
              <span className="avatar a0">{initials(name)}</span>
              <span>
                <b>{name}</b>
                <small>{titleRole[role]}</small>
              </span>
              <ChevronDown size={15} />
            </button>
          </div>
        </header>
        <main key={page}>
          <Greeting name={name} />
          <div className="heading">
            <div>
              <h1>
                {page === "Overview"
                  ? "Risk overview"
                  : page === "Cases"
                    ? "Case management"
                    : page}
              </h1>
              <p>{descriptions[page]}</p>
            </div>
            <div className="actions">
              {timeView && (
                <Select
                  icon={CalendarDays}
                  label="Date range"
                  value={days}
                  set={(v) => {
                    D(v);
                    Y(Date.now() / 1000);
                  }}
                  options={[
                    ["1", "Last 24 hours"],
                    ["7", "Last 7 days"],
                    ["30", "Last 30 days"],
                  ]}
                />
              )}
              {analyst && timeView && (
                <button
                  className="primary"
                  disabled={!loaded}
                  onClick={() => M("sim")}
                >
                  <Plus size={18} />
                  Simulate transaction
                </button>
              )}
            </div>
          </div>
          {error && (
            <div role="alert">
              {error}{" "}
              <button className="link" onClick={refresh}>
                Retry
              </button>
            </div>
          )}
          {!loaded && !error && <Skeleton label={page} />}
          {loaded && (
            <>
              {manager && page === "Manager review" && (
                <Queue
                  queue={queue}
                  completed={extra[page] || []}
                  open={open}
                />
              )}
              {manager &&
                (page === "Cases" || page === "Overview") &&
                queue.length > 0 && (
                  <section className="alertBanner referral">
                    <Landmark size={22} />
                    <div>
                      <b>
                        {queue.length}{" "}
                        {queue.length === 1 ? "ticket needs" : "tickets need"}{" "}
                        your decision
                      </b>
                      <p>
                        {queue.filter((e) => e.status === "Escalated").length}{" "}
                        employee escalations ·{" "}
                        {queue.filter((e) => e.status === "Appealed").length}{" "}
                        customer appeals · All dates
                      </p>
                    </div>
                    <button
                      className="outline"
                      onClick={() => go("Manager review")}
                    >
                      Review tickets <ArrowRight size={15} />
                    </button>
                  </section>
                )}
              {analyst && page === "Import data" && (
                <ImportFile refresh={refresh} open={open} />
              )}
              {manager && page === "Overview" && (
                <Overview {...{ open, go, days, now }} events={scoped} />
              )}
              {["Transactions", "Cases"].includes(page) && (
                <Listing
                  key={page + filter + days}
                  events={scoped}
                  open={open}
                  cases={page === "Cases"}
                  flaggedDefault={!admin && page === "Transactions"}
                  initial={filter}
                />
              )}
              {page === "Customers" && (
                <Customers
                  flaggedDefault={!admin}
                  {...{ profiles, events, open, now }}
                />
              )}
              {page === "Burst analysis" && <Bursts profiles={profiles} />}
              {page === "Network intelligence" && (
                <NetworkPage events={events} open={open} />
              )}
              {manager && page === "Model evaluation" && (
                <Evaluation data={extra[page]} />
              )}
              {page === "Customer tickets" && (
                <Desk
                  role={role}
                  items={extra[page]}
                  open={open}
                  refresh={refresh}
                />
              )}
              {admin && ["User access", "Audit log"].includes(page) && (
                <Admin data={extra[page]} page={page} refresh={refresh} />
              )}
            </>
          )}
        </main>
      </div>
      {modal === "opening" && (
        <Dialog
          title="Opening transaction"
          close={() => {
            detailId.current++;
            M("");
          }}
        >
          <Skeleton label="investigation" />
        </Dialog>
      )}
      {modal === "sim" && (
        <Simulator profiles={profiles} close={() => M("")} done={done} />
      )}
      {modal === "profile" && (
        <Dialog title="Your account" close={() => M("")}>
          <div className="form stack">
            <b>
              {name} · {titleRole[role]}
            </b>
            <ActionButton
              className="primary"
              onClick={async () => {
                try {
                  await api("logout", {});
                  onLogin(null);
                } catch (e) {
                  M("");
                  E(e.message);
                }
              }}
            >
              <LogOut size={17} />
              Sign out
            </ActionButton>
          </div>
        </Dialog>
      )}
      {modal === "alerts" && (
        <StaffNotifications
          cases={openCases}
          waiting={manager ? queue.length : 0}
          open={open}
          go={go}
          days={days}
          close={() => M("")}
        />
      )}
      {typeof modal === "object" && (
        <Review
          key={modal.id}
          d={modal}
          done={done}
          username={user.username}
          role={role}
          close={() => M("")}
        />
      )}
    </div>
  );
}
function App() {
  const [state, set] = useState(null),
    [fail, F] = useState("");
  const path = window.location.pathname;
  const portal = path.startsWith("/login/") ? path.split("/")[2] : "user";
  async function start() {
    F("");
    try {
      const session = await api("session");
      if (path === "/" && !session.user) {
        window.history.replaceState(null, "", "/login/user");
      }
      set({ ...session, user: path === "/" ? session.user : null });
    } catch (e) {
      F(e.message);
    }
  }
  useEffect(() => {
    start();
    function expired() {
      window.location.replace(
        "/login/" + (sessionStorage.getItem("portal") || portal),
      );
    }
    function sync() {
      if (window.location.pathname === "/") window.location.reload();
    }
    function restored(event) {
      if (event.persisted) window.location.reload();
    }
    window.addEventListener("expired", expired);
    window.addEventListener("storage", sync);
    window.addEventListener("pageshow", restored);
    return () => {
      window.removeEventListener("expired", expired);
      window.removeEventListener("storage", sync);
      window.removeEventListener("pageshow", restored);
    };
  }, []);
  function login(u) {
    if (u) sessionStorage.setItem("portal", portalFor[u.role]);
    const target = u ? "/" : "/login/" + portalFor[state.user.role];
    window.history.replaceState(null, "", target);
    try {
      localStorage.setItem("sentinel-session-change", Date.now().toString());
    } catch {}
    set({ ...state, user: u });
  }
  if (fail)
    return (
      <div className="empty">
        {fail}{" "}
        <button className="link" onClick={start}>
          Retry
        </button>
      </div>
    );
  if (!state) return <div className="empty">Connecting to Sentinel…</div>;
  if (state.user?.role === "customer")
    return <History user={state.user} onLogin={login} Brand={Brand} />;
  return state.user ? (
    <Workspace user={state.user} onLogin={login} bundle={state.bundle} />
  ) : (
    <Login portal={portal} onLogin={login} demo={state.demo} Brand={Brand} />
  );
}
createRoot(document.getElementById("root")).render(<App />);
