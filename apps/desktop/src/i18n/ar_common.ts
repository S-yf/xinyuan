import type { TranslationOverrides } from './define-locale'

export const arCommon = {
  common: {
    apply: 'تطبيق',
    back: 'رجوع',
    save: 'حفظ',
    saving: 'جار الحفظ...',
    cancel: 'إلغاء',
    change: 'تغيير',
    choose: 'اختيار',
    clear: 'مسح',
    close: 'إغلاق',
    collapse: 'طي',
    confirm: 'تأكيد',
    connect: 'اتصال',
    connecting: 'جار الاتصال',
    continue: 'متابعة',
    bots: 'الروبوتات',
    copied: 'تم النسخ',
    copy: 'نسخ',
    copyFailed: 'فشل النسخ',
    delete: 'حذف',
    docs: 'الوثائق',
    done: 'تم',
    error: 'خطأ',
    failed: 'فشل',
    free: 'مجاني',
    loading: 'جار التحميل...',
    notSet: 'غير مضبوط',
    refresh: 'تحديث',
    remove: 'إزالة',
    replace: 'استبدال',
    retry: 'إعادة المحاولة',
    run: 'تشغيل',
    send: 'إرسال',
    set: 'ضبط',
    skip: 'تخطي',
    update: 'تحديث',
    on: 'مفعل',
    off: 'معطل'
  },
  freePlanLimit: {
    title: 'لقد استنفدت حصتك المجانية',
    body: time =>
      (time ? `تتجدد حصتك المجانية الساعة ${time}. ` : '') +
      'تبدأ الخطط من 20 دولارًا أمريكيًا شهريًا وتشمل حصة يمكنك استخدامها مع أي نموذج. ويواصل Xinyuan العمل في السحابة حتى عندما يكون جهازك مطفأً.',
    status: time => (time ? `نفدت الحصة المجانية · تتجدد الساعة ${time}` : 'نفدت الحصة المجانية'),
    viewPlans: 'عرض الخطط',
    sendWhenResets: 'الإرسال عند تجدد الحصة',
    sendsAt: time => `سيُرسل الطلب الساعة ${time}`,
    welcomeBack: 'مرحبًا بعودتك! هل تودّ أن أرسل طلبك السابق؟',
    sendPrompt: 'إرسال الطلب السابق'
  },
  ui: {
    search: {
      clear: 'مسح البحث'
    },
    logs: {
      bottom: 'أسفل السجل',
      search: 'البحث في السجلات…',
      top: 'أعلى السجل'
    },
    pagination: {
      label: 'ترقيم الصفحات',
      previous: 'السابق',
      previousAria: 'الصفحة السابقة',
      next: 'التالي',
      nextAria: 'الصفحة التالية'
    },
    sidebar: {
      title: 'الشريط الجانبي',
      description: 'تنقل التطبيق',
      toggle: open => `${open ? 'إظهار' : 'إخفاء'} الشريط الجانبي`
    }
  }
} satisfies Pick<TranslationOverrides, 'common' | 'freePlanLimit' | 'ui'>
