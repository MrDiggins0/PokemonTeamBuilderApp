import { useEffect } from 'react'
import { supabase } from './services/supabase'

function App() {
  useEffect(() => {
    async function testConnection() {
      const { error } = await supabase
        .from('games')
        .select('*')
        .limit(1)

      if (error) {
        console.error('Supabase connection test:', error.message)
      } else {
        console.log('Supabase connection successful!')
      }
    }

    testConnection()
  }, [])

  return (
    <div>
      <h1>Pokemon Team Builder</h1>
      <p>Supabase connection test</p>
    </div>
  )
}

export default App