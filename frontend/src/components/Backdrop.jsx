import { useEffect, useState } from 'react'
import { fernMask } from '@/lib/fern'

export function Backdrop() {
  const [mask, setMask] = useState(null)

  useEffect(() => {
    let live = true
    fernMask().then((value) => live && setMask(value))
    return () => {
      live = false
    }
  }, [])

  return (
    <div aria-hidden="true" className="backdrop">
      <div className="backdrop-mesh backdrop-mesh-a" />
      <div className="backdrop-mesh backdrop-mesh-b" />
      <div className="backdrop-mesh backdrop-mesh-c" />
      <div className="backdrop-mesh backdrop-mesh-d" />
      {mask && <div className="backdrop-fern" style={{ '--fern-mask': `url(${mask})` }} />}
      <div className="backdrop-grain" />
    </div>
  )
}
