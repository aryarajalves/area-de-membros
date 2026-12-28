import React, { useState, useEffect } from 'react';
import PlatformCommunityFeedSettingsCard from './PlatformCommunityFeedSettingsCard';
import PlatformFreelanceSettingsCard from './PlatformFreelanceSettingsCard';
import PlatformAstrologySettingsCard from './PlatformAstrologySettingsCard';

export default function PlatformAdminFeatureControlsSection({
  currentUser,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
  addToast,
}) {
  const isManager = currentUser?.role === 'admin' || currentUser?.role === 'superadmin';
  const [communityFeedStudentsEnabled, setCommunityFeedStudentsEnabled] = useState(false);
  const [freelanceEnabled, setFreelanceEnabled] = useState(true);
  const [isAstrologyPlatform, setIsAstrologyPlatform] = useState(false);

  useEffect(() => {
    if (!isManager) return undefined;
    let isMounted = true;
    const fetchSettings = async () => {
      try {
        const res = await fetch('/api/v1/whitelabel');
        if (res.ok && isMounted) {
          const data = await res.json();
          setCommunityFeedStudentsEnabled(Boolean(data.community_feed_students_enabled));
          setFreelanceEnabled(data.freelance_enabled !== false);
          setIsAstrologyPlatform(Boolean(data.is_astrology_platform));
        }
      } catch (err) {
        console.error('Erro ao carregar controles de módulos da plataforma:', err);
      }
    };
    fetchSettings();
    return () => {
      isMounted = false;
    };
  }, [isManager]);

  if (!isManager) return null;

  return (
    <div
      data-testid="profile-admin-feature-controls"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '16px',
        marginTop: '24px',
        paddingTop: '20px',
        borderTop: cardBorder,
      }}
    >
      <PlatformCommunityFeedSettingsCard
        communityFeedStudentsEnabled={communityFeedStudentsEnabled}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
        addToast={addToast}
        onSettingChange={(val) => setCommunityFeedStudentsEnabled(val)}
      />

      <PlatformFreelanceSettingsCard
        freelanceEnabled={freelanceEnabled}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
        addToast={addToast}
        onSettingChange={(val) => setFreelanceEnabled(val)}
      />

      <PlatformAstrologySettingsCard
        isAstrologyPlatform={isAstrologyPlatform}
        currentUser={currentUser}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
        addToast={addToast}
        onSettingChange={(val) => setIsAstrologyPlatform(val)}
      />
    </div>
  );
}
