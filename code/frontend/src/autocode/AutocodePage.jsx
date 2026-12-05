import { useSearchParams } from "react-router-dom";
import SuggestTab from "./SuggestTab";
import ThemesTab from "./ThemesTab";

const TABS = [
  { id: "suggest", label: "Suggest from codebook" },
  { id: "themes", label: "Discover themes" },
];

// /autocode: run autocoding and review its suggestions. The tab is kept in ?tab=.
export default function AutocodePage({ codes, documents, reloadCodes, openPassage }) {
  const [params, setParams] = useSearchParams();
  const requested = TABS.find((tab) => tab.id === params.get("tab") && !tab.disabled);
  const active = requested?.id ?? "suggest";

  return <div className="autocode-page">
    <p className="eyebrow">Analyze</p>
    <h1>Autocode</h1>
    <p className="subtitle">Suggestions are never applied until you accept them.</p>
    <div className="autocode-tabs" role="tablist">
      {TABS.map((tab) => <button
        key={tab.id}
        role="tab"
        aria-selected={active === tab.id}
        className={active === tab.id ? "active" : ""}
        disabled={tab.disabled}
        onClick={() => setParams({ tab: tab.id })}
      >{tab.label}{tab.disabled && <small>Coming soon</small>}</button>)}
    </div>
    {active === "suggest" && <SuggestTab codes={codes} documents={documents} reloadCodes={reloadCodes} openPassage={openPassage} />}
    {active === "themes" && <ThemesTab documents={documents} reloadCodes={reloadCodes} openPassage={openPassage} />}
  </div>;
}
