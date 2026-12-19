import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './components/fonts'
import './index.css'
import App from './App'
import { captureOAuthReturn } from './services/account'

captureOAuthReturn() // before anything reads the address

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
