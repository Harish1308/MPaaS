import TaskCard from './TaskCard.jsx'

export default function TaskList({ tasks, onCancel }) {
  if (tasks.length === 0) {
    return (
      <div className="card empty">
        <p>No tasks yet — upload your first image to begin.</p>
      </div>
    )
  }
  return (
    <ul className="task-list">
      {tasks.map((t) => (
        <li key={t.id}>
          <TaskCard task={t} onCancel={onCancel} />
        </li>
      ))}
    </ul>
  )
}
