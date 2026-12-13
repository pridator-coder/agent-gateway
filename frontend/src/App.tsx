import { ToolCallTable } from './components/ToolCallTable'

export default function App() {
  return (
    <main className="mx-auto max-w-4xl p-8">
      <h1 className="mb-6 text-2xl font-medium">Tool calls</h1>
      <ToolCallTable />
    </main>
  )
}