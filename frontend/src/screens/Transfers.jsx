export default function Transfers() {
  return (
    <>
      <div className="header">
        <div className="heading">
          <p className="title">Transfers</p>
          <p className="small muted">Files being sent and received.</p>
        </div>
      </div>
      <div className="eyebrow-wrap">
        {/* TODO: show real transfers: in progress, needs attention and completed, with their buttons (UI-06). */}
        <p className="eyebrow">In progress</p>
      </div>
      <div className="list">
        <div className="empty">
          <p className="caption muted">No transfers yet</p>
        </div>
      </div>
    </>
  )
}
