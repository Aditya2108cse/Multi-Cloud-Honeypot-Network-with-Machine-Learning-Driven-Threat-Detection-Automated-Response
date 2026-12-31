import api from '../services/api'
import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send,
  X,
  Sparkles,
  AlertTriangle,
  FileText,
  Calendar,
  Bot,
  Loader2,
} from 'lucide-react'

const AIAssistant = () => {
  const [isOpen, setIsOpen] = useState(false)
  const [minimized, setMinimized] = useState(false)
  const [messages, setMessages] = useState([
    {
      id: 1,
      type: 'assistant',
      content: "Local rule-based assistant. I can summarize available event data and explain general defensive practices. No AI service is connected.",
      timestamp: new Date(),
    }
  ])
  const [input, setInput] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const messagesEndRef = useRef(null)
  const panelRef = useRef(null)
  

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const quickActions = [
    { label: 'Show threat summary', icon: AlertTriangle },
    { label: 'Show security summary', icon: FileText },
    { label: "What's new today?", icon: Calendar },
  ]

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!input.trim() || isTyping) return

    const userMessage = {
      id: Date.now(),
      type: 'user',
      content: input,
      timestamp: new Date(),
    }

    setMessages(prev => [...prev, userMessage])
    const userInput = input
    setInput('')
    setIsTyping(true)

    let response
    try {
      const query = userInput.toLowerCase()
      if (/report|critical|threat|today|new|status/.test(query)) {
        const kpi = await api.getKPI()
        const value = v => v == null ? 'Unavailable' : String(v)
        response = 'Observed log summary (not classified by ML):\n'
          + 'Events: ' + value(kpi.total_alerts) + '\n'
          + 'Exported IPs: ' + value(kpi.correlated_threats) + '\n'
          + 'Verified block total: ' + value(kpi.blocked_ips) + '\n'
          + 'Review the Alerts and Provider Checks pages for details. Historical time windows and confirmed severity are not available yet.'
      } else {
        response = 'General defensive guidance: review the event evidence, verify the source using authorized monitoring, and consult your administrator before changing firewall rules. Ask for a threat summary or status to view available operational data.'
      }
    } catch (err) {
      response = 'Operational data unavailable: ' + err.message
    }
    setMessages(prev => [...prev, { id: Date.now() + 1, type: 'assistant', content: response, timestamp: new Date() }])
    setIsTyping(false)
  }

  if (minimized) {
    return (
      <motion.button
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1, y: [0, -4, 0] }}
        transition={{ y: { duration: 2, repeat: Infinity, ease: 'easeInOut' } }}
        onClick={() => setMinimized(false)}
        className="fixed bottom-6 right-6 z-50 w-14 h-14 rounded-2xl bg-primary-500 text-white shadow-lg flex items-center justify-center hover:scale-105 transition-transform"
        aria-label="Open AI Assistant"
      >
        <Sparkles className="w-7 h-7" />
      </motion.button>
    )
  }

  return (
    <AnimatePresence>
      {(isOpen || !minimized) && (
        <motion.div
          initial={{ opacity: 0, y: 100, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 100, scale: 0.95 }}
          transition={{ type: 'spring', damping: 25, stiffness: 200 }}
          className="fixed bottom-6 right-6 z-50 w-96 lg:w-[380px] max-h-[600px]"
          ref={panelRef}
        >
          {/* Assistant Panel */}
          <div className="glass-card rounded-2xl overflow-hidden shadow-xl border border-beige-300 flex flex-col">
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-beige-200 bg-gradient-to-r from-primary-50 to-beige-50">
              <div className="flex items-center gap-3">
                <motion.div
                  animate={{ rotate: [0, 5, -5, 0] }}
                  transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
                  className="w-10 h-10 rounded-xl bg-primary-100 flex items-center justify-center"
                >
                  <Bot className="w-5 h-5 text-primary-600" />
                </motion.div>
                <div>
                  <p className="font-semibold text-dark-900">Local Security Assistant</p>
                  <div className="flex items-center gap-1.5 text-xs">
                    <motion.span
                      animate={{ scale: [1, 1.3, 1] }}
                      transition={{ duration: 1.5, repeat: Infinity }}
                      className="w-1.5 h-1.5 rounded-full bg-primary-500"
                    />
                    <span className="text-primary-600 font-medium">Online</span>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setMinimized(true)}
                  className="p-1.5 rounded-lg text-dark-400 hover:bg-white hover:text-dark-700 transition-colors"
                  aria-label="Minimize"
                >
                  <motion.svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </motion.svg>
                </button>
                <button
                  onClick={() => setIsOpen(false)}
                  className="p-1.5 rounded-lg text-dark-400 hover:bg-white hover:text-dark-700 transition-colors"
                  aria-label="Close"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin" style={{ maxHeight: '380px' }}>
              {messages.map((message) => (
                <motion.div
                  key={message.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3 }}
                  className={`flex gap-3 ${message.type === 'user' ? 'flex-row-reverse' : ''}`}
                >
                  {message.type === 'assistant' && (
                    <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                      <Bot className="w-4 h-4 text-primary-600" />
                    </div>
                  )}
                  {message.type === 'user' && (
                    <div className="w-8 h-8 rounded-full bg-beige-200 flex items-center justify-center flex-shrink-0 mt-0.5">
                      <span className="w-4 h-4 text-dark-600" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] px-4 py-3 rounded-2xl ${
                      message.type === 'assistant'
                        ? 'bg-beige-100 rounded-bl-md text-dark-900'
                        : 'bg-primary-500 rounded-br-md text-white'
                    }`}
                  >
                    <p className="text-sm leading-relaxed whitespace-pre-wrap">{message.content}</p>
                    <p className={`text-xs mt-1 opacity-70 ${message.type === 'user' ? 'text-primary-100' : 'text-dark-500'}`}>
                      {message.timestamp.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })}
                    </p>
                  </div>
                </motion.div>
              ))}
              
              {isTyping && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="flex gap-3"
                >
                  <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                    <motion.div
                      animate={{ scale: [0.5, 1, 0.5] }}
                      transition={{ duration: 0.6, repeat: Infinity, delay: 0 }}
                      className="w-2 h-2 rounded-full bg-primary-500"
                    />
                  </div>
                  <div className="px-4 py-3 bg-beige-100 rounded-2xl rounded-bl-md">
                    <div className="flex gap-1">
                      <motion.div
                        animate={{ y: [0, -4, 0] }}
                        transition={{ duration: 0.6, repeat: Infinity, delay: 0 }}
                        className="w-2 h-2 rounded-full bg-primary-400"
                      />
                      <motion.div
                        animate={{ y: [0, -4, 0] }}
                        transition={{ duration: 0.6, repeat: Infinity, delay: 0.1 }}
                        className="w-2 h-2 rounded-full bg-primary-400"
                      />
                      <motion.div
                        animate={{ y: [0, -4, 0] }}
                        transition={{ duration: 0.6, repeat: Infinity, delay: 0.2 }}
                        className="w-2 h-2 rounded-full bg-primary-400"
                      />
                    </div>
                  </div>
                </motion.div>
              )}
              
              <div ref={messagesEndRef} />
            </div>

            {/* Quick Actions */}
            <div className="px-4 pb-3 border-t border-beige-200">
              <p className="text-xs text-dark-400 mb-2 px-1">Quick actions:</p>
              <div className="flex flex-wrap gap-2">
                {quickActions.map((action, idx) => (
                  <motion.button
                    key={action.label}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.1 + idx * 0.05 }}
                    onClick={() => {
                      setInput(action.label)
                      handleSubmit(new Event('submit'))
                    }}
                    className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
                  >
                    <action.icon className="w-3.5 h-3.5" />
                    <span>{action.label}</span>
                  </motion.button>
                ))}
              </div>
            </div>

            {/* Input */}
            <div className="p-4 border-t border-beige-200">
              <form onSubmit={handleSubmit} className="flex gap-2">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask me anything..."
                  className="input-field flex-1 text-sm pr-10"
                  disabled={isTyping}
                />
                <button
                  type="submit"
                  disabled={!input.trim() || isTyping}
                  className="btn-primary p-2.5 flex items-center justify-center disabled:opacity-50 disabled:cursor-not-allowed"
                  aria-label="Send message"
                >
                  {isTyping ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Send className="w-5 h-5" />
                  )}
                </button>
              </form>
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export default AIAssistant
