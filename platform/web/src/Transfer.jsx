import React, { useState, useEffect, useId } from "react";
import { Info, Send, ArrowRight, ShieldCheck } from "lucide-react";
import { api, Dialog, rupees, tx } from "./base";

export function Field({ label, hint, children }) {
  const id = useId(),
    [visible, set] = useState(false);
  return (
    <div className="paymentField">
      <div className="hintHead">
        <label htmlFor={id}>{label}</label>
        <button
          type="button"
          aria-label={"Help for " + label}
          aria-expanded={visible}
          aria-describedby={visible ? id + "-help" : undefined}
          onMouseEnter={() => set(true)}
          onMouseLeave={() => set(false)}
          onFocus={() => set(true)}
          onBlur={() => set(false)}
          onClick={() => set(true)}
          onKeyDown={(e) => {
            if (e.key === "Escape" && visible) {
              e.preventDefault();
              e.stopPropagation();
              set(false);
            }
          }}
        >
          <Info size={16} />
        </button>
        {visible && (
          <span role="tooltip" id={id + "-help"}>
            {hint}
          </span>
        )}
      </div>
      {React.cloneElement(children, { id })}
    </div>
  );
}

export function Transfer({ close, posted, sender }) {
  const [list, L] = useState(null),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [receipt, R] = useState(null),
    [details, D] = useState({ payee: "", amount: "", channel: "UPI" }),
    [review, V] = useState(false),
    [key, K] = useState(() => crypto.randomUUID());
  function edit(field) {
    return {
      value: details[field],
      onChange: (e) => {
        D({ ...details, [field]: e.target.value });
        K(crypto.randomUUID());
        E("");
      },
    };
  }
  async function load() {
    E("");
    try {
      L(await api("payees"));
    } catch (e) {
      E(e.message);
    }
  }
  useEffect(() => {
    load();
  }, []);
  const person = list?.find((x) => x.handle === details.payee),
    amount = Math.round(Number(details.amount) * 100);
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    if (
      !person ||
      !/^\d+(\.\d{1,2})?$/.test(details.amount) ||
      amount < 100 ||
      amount > 10000000
    ) {
      E(
        "Choose a recipient and enter ₹1 to ₹1,00,000 with up to two decimal places.",
      );
      return;
    }
    if (!review) {
      V(true);
      return;
    }
    B(true);
    E("");
    try {
      const { id } = await api("transfers", { ...details, amount }, key);
      R(id);
      await posted();
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <Dialog
      title={
        receipt
          ? "Transfer submitted"
          : review
            ? "Review transfer"
            : "Send money"
      }
      close={() => {
        if (!busy) close();
      }}
    >
      <form className="form sendMoney" onSubmit={submit}>
        <p className="demoNote">
          <ShieldCheck size={18} />
          Simulation only. No real money moves.
        </p>
        {!review ? (
          <>
            <Field
              label="Recipient"
              hint="Choose another demo customer by name. Their account details are filled in securely."
            >
              <select {...edit("payee")} required disabled={!list?.length}>
                <option value="">
                  {!list
                    ? "Loading customers…"
                    : list.length
                      ? "Choose a customer"
                      : "No other demo customers"}
                </option>
                {list?.map((x) => (
                  <option value={x.handle} key={x.handle}>
                    {x.name} · {x.handle}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              label="Amount (₹)"
              hint="Use a realistic amount such as ₹850 for groceries. The demo allows ₹1 to ₹1,00,000 per transfer."
            >
              <input
                {...edit("amount")}
                required
                inputMode="decimal"
                type="number"
                min="1"
                max="100000"
                step="0.01"
                placeholder="0.00"
              />
            </Field>
            <Field
              label="Payment channel"
              hint="Choose how you would send this payment. UPI is typical for everyday transfers."
            >
              <select {...edit("channel")}>
                {["UPI", "Mobile", "Web"].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </Field>
          </>
        ) : (
          <div className="receipt">
            <small>{receipt ? tx(receipt) : "Transfer amount"}</small>
            <strong>{rupees(amount)}</strong>
            <div>
              {sender}
              <ArrowRight size={16} />
              <b>{person.name}</b>
            </div>
            <small>
              {details.channel} · {person.handle}
            </small>
          </div>
        )}
        {error && <p role="alert">{error}</p>}
        {receipt ? (
          <>
            <p>
              Check the approval status in My transactions. Payments under
              review are held until the bank decides.
            </p>
            <button type="button" className="primary" onClick={close}>
              Back to transactions
            </button>
          </>
        ) : (
          <>
            {!list && error ? (
              <button type="button" className="outline" onClick={load}>
                Retry
              </button>
            ) : (
              <button
                className="primary"
                disabled={busy || !list?.length}
                aria-busy={busy}
              >
                <Send size={16} />
                {busy
                  ? "Submitting…"
                  : review
                    ? "Confirm transfer"
                    : "Review transfer"}
              </button>
            )}
            {review && (
              <button
                type="button"
                disabled={busy}
                className="outline"
                onClick={() => V(false)}
              >
                Edit details
              </button>
            )}
          </>
        )}
      </form>
    </Dialog>
  );
}
