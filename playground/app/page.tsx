import ClearButton from "./clear-button";
import styles from "./page.module.css";

const repository = "https://github.com/easonwong-de/Geist-GPT";

export default function Playground() {
  return (
    <>
      <header className={styles.header}>
        <h1>Geist GPT</h1>
        <nav>
          <a
            target="_blank"
            rel="noopener noreferrer"
            href={repository}
            aria-label="GitHub"
          >
            <svg
              width="16"
              height="16"
              viewBox="-1.6 -1.8 19.2 19.2"
              fill="currentColor"
              aria-hidden="true"
            >
              <path d="M8 0a8 8 0 0 0-2.53 15.59c.4.07.55-.17.55-.38v-1.49c-2.23.48-2.7-1.07-2.7-1.07-.36-.93-.89-1.17-.89-1.17-.73-.5.05-.49.05-.49.8.06 1.23.83 1.23.83.72 1.22 1.88.87 2.34.66.07-.52.28-.87.51-1.07-1.78-.2-3.65-.89-3.65-3.96 0-.87.31-1.59.83-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.22 2.2.82a7.65 7.65 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.08-1.88 3.75-3.66 3.95.29.25.54.74.54 1.49v2.32c0 .21.14.46.55.38A8 8 0 0 0 8 0Z" />
            </svg>
            <span>GitHub</span>
          </a>
          <a
            target="_blank"
            rel="noopener noreferrer"
            className={styles.download}
            href={repository + "/releases/latest"}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3v12m-5-5 5 5 5-5M3 17v4h18v-4" />
            </svg>
            Download
          </a>
        </nav>
      </header>
      <main className={styles.main}>
        <form id="playground">
          <textarea
            aria-label="Type to try Geist GPT"
            placeholder="Type here…"
            spellCheck={false}
            autoCorrect="off"
            autoCapitalize="off"
            autoComplete="off"
            defaultValue="you are a"
          />
        </form>
      </main>
      <footer className={styles.footer}>
        <span>
          By{" "}
          <a
            target="_blank"
            rel="noopener noreferrer"
            href="https://github.com/easonwong-de"
          >
            Eason
          </a>{" "}
          &amp;{" "}
          <a
            target="_blank"
            rel="noopener noreferrer"
            href="https://github.com/yaoyu-27"
          >
            Yue
          </a>
        </span>
        <div className={styles.actions}>
          <ClearButton />
          <button form="playground" type="reset">
            <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 4v6h6M3.3 10a9 9 0 1 1 1.1 7" />
            </svg>
            Reset
          </button>
        </div>
      </footer>
    </>
  );
}
