import Editor from "./Editor";

import styles from "./page.module.css";

const repository = "https://github.com/easonwong-de/Geist-GPT";

export default function Playground() {
	return (
		<>
			<header className={styles.header}>
				<h1>
					Geist GPT{" "}
					<span className={styles.version}>
						{process.env.NEXT_PUBLIC_FONT_VERSION}
					</span>
				</h1>
				<nav>
					<a
						target="_blank"
						rel="noopener noreferrer"
						href={repository}
						aria-label="GitHub"
					>
						<span
							className={`${styles.icon} ${styles.githubIcon}`}
							aria-hidden="true"
						/>
						<span className={styles.githubLabel}>GitHub</span>
					</a>
					<a
						target="_blank"
						rel="noopener noreferrer"
						className={styles.download}
						href={repository + "/releases/latest"}
					>
						<span
							className={`${styles.icon} ${styles.downloadIcon}`}
							aria-hidden="true"
						/>
						Download
					</a>
				</nav>
			</header>
			<main className={styles.main}>
				<Editor />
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
					<button form="playground" type="submit">
						<span
							className={`${styles.icon} ${styles.clearIcon}`}
							aria-hidden="true"
						/>
						Clear
					</button>
					<button form="playground" type="reset">
						<span
							className={`${styles.icon} ${styles.resetIcon}`}
							aria-hidden="true"
						/>
						Reset
					</button>
				</div>
			</footer>
		</>
	);
}
