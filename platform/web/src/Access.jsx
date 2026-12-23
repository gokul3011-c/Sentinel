import React, { useState } from "react";
import {
  UserRound,
  Landmark,
  BriefcaseBusiness,
  ShieldCheck,
  ArrowRight,
  LockKeyhole,
  Eye,
  EyeOff,
} from "lucide-react";
import { Theme } from "./Portal";
import { api } from "./base";
import "./access.css";

export const portalFor = {
  manager: "manager",
  customer: "user",
  analyst: "employee",
  admin: "admin",
};
const portals = {
  user: {
    title: "User",
    icon: UserRound,
    description: "Check payments and request review of a decline.",
    caption:
      "Find any payment and see whether it was approved, declined or is still under review.",
  },
  employee: {
    title: "Bank employee",
    icon: BriefcaseBusiness,
    description: "Access your queue and investigate flagged payments.",
    caption:
      "Compare each transaction with the customer’s history and see what triggered a review.",
  },
  manager: {
    title: "Bank manager",
    icon: Landmark,
    description: "Review escalations, appeals and fraud trends.",
    caption:
      "Explore alert patterns and see how many suspicious payments the risk engine detected.",
  },
  admin: {
    title: "Admin",
    icon: ShieldCheck,
    description: "Manage user access and inspect the audit log.",
    caption:
      "Control access to banking tools and trace decisions across the review process.",
  },
};
function SecurityArt() {
  const shield =
    "M300 85 Q343 115 413 130 L413 219 C413 301 349 345 300 371 C251 345 187 301 187 219 L187 130 Q257 115 300 85Z";
  const nodes = [
    [72, 208],
    [145, 94],
    [474, 123],
    [538, 273],
    [136, 345],
    [429, 374],
    [361, 39],
    [239, 418],
  ];
  return (
    <svg aria-hidden="true" viewBox="0 0 600 460" className="securityArt">
      <defs>
        <linearGradient id="edge" x1="0" y1="0" x2=".8" y2="1">
          <stop stopColor="#d4edff" />
          <stop offset=".43" stopColor="#79d5ff" />
          <stop offset=".72" stopColor="#547fff" />
          <stop offset="1" stopColor="#b2eeff" />
        </linearGradient>
        <linearGradient id="face" x1=".1" y1="0" x2="1" y2="1">
          <stop stopColor="#438cf7" />
          <stop offset=".44" stopColor="#2454c2" />
          <stop offset="1" stopColor="#0c215a" />
        </linearGradient>
        <radialGradient id="light">
          <stop stopColor="#9beeff" />
          <stop offset=".23" stopColor="#4dafff" stopOpacity=".72" />
          <stop offset="1" stopColor="#4883ff" stopOpacity="0" />
        </radialGradient>
        <pattern
          width="12"
          height="12"
          id="pixels"
          patternUnits="userSpaceOnUse"
        >
          <circle cx="6" cy="6" r=".9" fill="#aeefff" opacity=".52" />
        </pattern>
        <filter id="bloom" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="8" />
        </filter>
      </defs>
      <g fill="none" stroke="#75aeff">
        {[164, 190, 216, 250, 285, 332].map((r, i) => (
          <circle
            key={r}
            cx="300"
            cy="230"
            r={r}
            opacity={0.38 - i * 0.05}
            strokeDasharray={i % 2 ? "2 7" : ""}
          />
        ))}
        {nodes.map(([x, y], i) => (
          <path key={i} d={"M" + x + " " + y + " L300 230"} opacity=".25" />
        ))}
        <ellipse
          cx="300"
          cy="230"
          rx="294"
          ry="100"
          transform="rotate(-20 300 230)"
          opacity=".45"
        />
        <ellipse
          cx="300"
          cy="230"
          rx="276"
          ry="93"
          transform="rotate(24 300 230)"
          opacity=".27"
        />
      </g>
      {nodes.map(([x, y], i) => (
        <g key={i} transform={"translate(" + x + "," + y + ")"}>
          <circle r={i % 3 ? 16 : 28} fill="url(#light)" />
          <circle r={i % 3 ? 3 : 5} fill="#bcf5ff" stroke="#fff" />
        </g>
      ))}
      <path
        d={shield}
        fill="none"
        stroke="#4ab7ff"
        filter="url(#bloom)"
        strokeWidth="14"
        opacity=".65"
      />
      <path d={shield} fill="#193688" stroke="url(#edge)" strokeWidth="2.5" />
      <path
        d={shield}
        transform="translate(22.5 17) scale(.925)"
        stroke="url(#edge)"
        strokeWidth="1.4"
        fill="url(#face)"
      />
      <path
        d="M300 98 L300 358 Q193 301 195 222 V137 Q262 121 300 98"
        fill="#99deff"
        opacity=".13"
      />
      <path
        d={shield}
        transform="translate(39 30) scale(.87)"
        fill="url(#pixels)"
      />
      <path
        d="M239 226h32l18-54 27 104 17-54h28"
        fill="none"
        stroke="#60e9ff"
        filter="url(#bloom)"
        strokeWidth="15"
      />
      <path
        d="M239 226h32l18-54 27 104 17-54h28"
        fill="none"
        stroke="white"
        strokeWidth="8"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
export function Login({ portal, onLogin, Brand, demo }) {
  const info = portals[portal];
  const form = React.useRef(null);
  const [accounts, set] = useState([]);
  React.useEffect(() => {
    if (demo)
      api("demo/" + portal)
        .then(set)
        .catch((e) => setError(e.message));
  }, [portal, demo]);
  function fill(account) {
    form.current.elements.username.value = account.username;
    form.current.elements.password.value = account.password;
    setError("");
    form.current.querySelector(".primary").focus();
  }

  const [show, reveal] = useState(false),
    [pending, wait] = useState(false),
    [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    wait(true);
    setError("");
    try {
      onLogin(
        await api("login", {
          portal,
          username: data.get("username").trim(),
          password: data.get("password"),
        }),
      );
    } catch (e) {
      setError(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="access">
      <div className="entry">
        <div className="loginBrand">
          <Brand />
          <Theme />
        </div>
        <div className="entryContent">
          <div
            className="portals"
            aria-label="Sign-in portals"
            role="navigation"
          >
            {Object.entries(portals).map(([path, { icon: Icon, title }]) => (
              <a
                key={path}
                href={"/login/" + path}
                aria-current={path === portal ? "page" : undefined}
              >
                <Icon size={17} />
                {title}
              </a>
            ))}
          </div>
          <h1>{info.title} sign in</h1>
          <p>{info.description}</p>
          <form ref={form} onSubmit={submit}>
            <label htmlFor="username">Username</label>
            <div className="credential">
              <UserRound size={19} />
              <input
                id="username"
                name="username"
                autoComplete="username"
                placeholder="Enter your username"
                required
                maxLength={40}
              />
            </div>
            <label htmlFor="password">Password</label>
            <div className="credential">
              <LockKeyhole size={19} />
              <input
                name="password"
                id="password"
                required
                type={show ? "text" : "password"}
                placeholder="Enter your password"
                autoComplete="current-password"
                maxLength={128}
              />
              <button
                className="icon"
                type="button"
                aria-label={show ? "Hide password" : "Show password"}
                onClick={() => reveal(!show)}
              >
                {show ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {error && <p role="alert">{error}</p>}
            <button className="primary" aria-busy={pending} disabled={pending}>
              {pending ? "Signing in…" : "Sign in"} <ArrowRight size={18} />
            </button>
          </form>
          {demo && accounts.length > 0 && (
            <section className="demoBox">
              <div>
                <b>Demo credentials</b>
                <small>Select to fill</small>
              </div>
              {accounts.length > 3 && (
                <label className="demoPick">
                  Choose a demo account
                  <select
                    aria-label="Demo account"
                    value=""
                    onChange={(e) => {
                      const a = accounts.find(
                        (x) => x.username === e.target.value,
                      );
                      if (a) fill(a);
                    }}
                  >
                    <option value="" disabled>
                      All customer accounts
                    </option>
                    {accounts.map((a) => (
                      <option key={a.username} value={a.username}>
                        {a.account} · {a.name} · {a.username}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {accounts.slice(0, 3).map((a) => (
                <button
                  key={a.username}
                  onClick={() => fill(a)}
                  aria-label={"Fill " + a.username}
                  disabled={pending}
                >
                  <span>{a.username}</span>
                  <code>{a.password}</code>
                  <ArrowRight size={14} />
                </button>
              ))}
            </section>
          )}
        </div>
        <small>
          <ShieldCheck size={16} />
          {demo
            ? "Synthetic banking demo · Team War Lords"
            : "Authorized access only"}
        </small>
      </div>
      <div className="identity">
        <SecurityArt />
        <div className="message">
          <h2>
            Behavioral Fraud
            <br />
            Intelligence
          </h2>
          <p>{info.caption}</p>
        </div>
      </div>
    </div>
  );
}
