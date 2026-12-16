import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { GoogleOAuthProvider } from '@react-oauth/google'
import '@fontsource/fraunces'
import '@fontsource/plus-jakarta-sans'
import '@fontsource/caveat'
import './index.css'
import App from './App.jsx'
import UserContext from './context/UserContext.jsx'
import DocumentsContext from './context/DocumentsContext.jsx'
import ChatContext from './context/ChatContext.jsx'
import QuizContext from './context/QuizContext.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <GoogleOAuthProvider clientId={import.meta.env.VITE_GOOGLE_CLIENT_ID || ''}>
      <UserContext>
        <BrowserRouter>
          <DocumentsContext>
            <ChatContext>
              <QuizContext>
                <App />
              </QuizContext>
            </ChatContext>
          </DocumentsContext>
        </BrowserRouter>
      </UserContext>
    </GoogleOAuthProvider>
  </StrictMode>,
)
