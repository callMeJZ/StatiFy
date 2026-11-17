import { Icon } from "./Icons";

export function LoadingState({ label }: { label: string }) {
  return <div className="sr-only" role="status">{label}</div>;
}

export function ErrorState({ title, message }: { title: string; message: string }) {
  return <div className="notice notice-error" role="alert"><span className="notice-icon"><Icon name="user" size={19} /></span><div><strong>{title}</strong><p>{message}</p></div></div>;
}

export function EmptyState({ title, message }: { title: string; message: string }) {
  return <div className="empty-state"><div className="empty-illustration" aria-hidden="true"><div className="empty-paper"><span /><span /><span /></div><span className="empty-spark">✳</span></div><h3>{title}</h3><p>{message}</p></div>;
}
