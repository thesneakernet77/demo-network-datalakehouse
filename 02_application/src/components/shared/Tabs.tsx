import { createContext, useContext, useState, ReactNode } from 'react';

interface TabsContextType {
  activeTab: string;
  setActiveTab: (value: string) => void;
}

const TabsContext = createContext<TabsContextType | undefined>(undefined);

export const Tabs = ({
  defaultValue,
  children,
  className = '',
}: {
  defaultValue: string;
  children: ReactNode;
  className?: string;
}) => {
  const [activeTab, setActiveTab] = useState(defaultValue);

  return (
    <TabsContext.Provider value={{ activeTab, setActiveTab }}>
      <div className={className}>{children}</div>
    </TabsContext.Provider>
  );
};

export const TabsList = ({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) => {
  return (
    <div className={`flex space-x-2 border-b border-gray-700 ${className}`}>
      {children}
    </div>
  );
};

export const TabsTrigger = ({
  value,
  children,
  variant = 'default',
}: {
  value: string;
  children: ReactNode;
  variant?: 'default' | 'orange';
}) => {
  const context = useContext(TabsContext);
  if (!context) throw new Error('TabsTrigger must be used within Tabs');

  const { activeTab, setActiveTab } = context;
  const isActive = activeTab === value;

  const activeStyles = variant === 'orange'
    ? 'text-orange-500 border-b-2 border-orange-500'
    : 'text-blue-500 border-b-2 border-blue-500';

  const inactiveStyles = variant === 'orange'
    ? 'text-orange-400 hover:text-orange-300'
    : 'text-gray-400 hover:text-white';

  return (
    <button
      onClick={() => setActiveTab(value)}
      className={`px-4 py-2 font-medium text-sm transition-colors ${
        isActive ? activeStyles : inactiveStyles
      }`}
    >
      {children}
    </button>
  );
};

export const TabsContent = ({
  value,
  children,
}: {
  value: string;
  children: ReactNode;
}) => {
  const context = useContext(TabsContext);
  if (!context) throw new Error('TabsContent must be used within Tabs');

  const { activeTab } = context;

  if (activeTab !== value) return null;

  return <div>{children}</div>
};
