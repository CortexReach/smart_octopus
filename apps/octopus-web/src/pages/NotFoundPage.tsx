import type React from 'react';
import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Home } from 'lucide-react';
import { OctopusMascot } from '../components/brand/OctopusMascot';
import { useUiLanguage } from '../contexts/UiLanguageContext';

const NotFoundPage: React.FC = () => {
  const navigate = useNavigate();
  const { language, t } = useUiLanguage();
  const zh = language === 'zh';

  useEffect(() => {
    document.title = t('notFound.pageTitle');
  }, [t]);

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden px-4 text-center">
      {/* ink halo backdrop */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.55]"
        style={{
          background:
            'radial-gradient(40% 36% at 50% 38%, hsl(var(--primary) / 0.12), transparent 70%)',
        }}
      />

      <div className="relative">
        <OctopusMascot className="mx-auto h-44 w-44 drop-shadow-[0_18px_40px_hsl(var(--primary)/0.18)]" />
        <span className="text-gradient-gold mt-4 block font-display text-7xl font-bold">
          404
        </span>
      </div>

      <h1 className="mt-4 font-display text-2xl font-semibold text-foreground">
        {zh ? '这片海域空空如也' : 'Nothing in these waters'}
      </h1>
      <p className="mt-2 max-w-sm text-sm text-secondary-text">
        {zh
          ? '章鱼的八条触手也没找到这一页，它可能已经游走或从未存在。'
          : 'Not even eight arms could find this page — it may have drifted away or never existed.'}
      </p>

      <button
        type="button"
        className="btn-primary mt-8 inline-flex items-center gap-2"
        onClick={() => navigate('/')}
      >
        <Home className="h-4 w-4" />
        {zh ? '返回首页' : 'Back to home'}
      </button>
    </div>
  );
};

export default NotFoundPage;
