package com.banban.aireply.ai

/**
 * Multilingual reply template bank.
 *
 * Base templates are keyed by (intent, language). Personality is applied by
 * [ReplyGenerator] as opener/closer transforms, which keeps the bank small
 * while still producing distinct voices:
 *  - FRIENDLY     warm opener, occasional heart
 *  - PROFESSIONAL formal opener, no emoji, polite closer
 *  - FUNNY        playful opener + humorous suffix
 *  - SALES        enthusiastic opener + call-to-action closer
 *
 * Placeholders: {name} {store} {product} {priceInfo}
 */
object ReplyTemplates {

    private fun bank(
        en: List<String>, fr: List<String>, ar: List<String>, darija: List<String>
    ): Map<SupportedLanguage, List<String>> = mapOf(
        SupportedLanguage.ENGLISH to en,
        SupportedLanguage.FRENCH to fr,
        SupportedLanguage.ARABIC to ar,
        SupportedLanguage.DARIJA to darija
    )

    val bases: Map<CommentIntent, Map<SupportedLanguage, List<String>>> = mapOf(

        CommentIntent.PRICE_INQUIRY to bank(
            en = listOf(
                "Thanks for your interest! {priceInfo} You'll find all the details in our store ❤️",
                "Hi! The price of {product} is {priceInfo} Feel free to send us a DM to order 💌"
            ),
            fr = listOf(
                "Merci pour votre intérêt ! {priceInfo} Tous les détails sont dans notre boutique ❤️",
                "Bonjour ! Le prix de {product} est {priceInfo} Écrivez-nous en DM pour commander 💌"
            ),
            ar = listOf(
                "شكرا لاهتمامك! {priceInfo} ستجد كل التفاصيل في متجرنا ❤️",
                "أهلا بك! ثمن {product} هو {priceInfo} راسلنا في الخاص للطلب 💌"
            ),
            darija = listOf(
                "شكرا على الاهتمام ديالك! {priceInfo} غادي تلقى كلشي في المتجر ديالنا ❤️",
                "أهلا بيك! ثمن {product} هو {priceInfo} صيفط لينا في الخاص باش تطلب 💌"
            )
        ),

        CommentIntent.ORDER_PURCHASE to bank(
            en = listOf(
                "Great choice! 📩 Send us a DM with your city and phone number and we'll confirm your order right away.",
                "Thank you! 🙌 To order {product}, just send us your name, city and address in DM and we'll take care of the rest."
            ),
            fr = listOf(
                "Excellent choix ! 📩 Envoyez-nous un message avec votre ville et votre numéro, et on confirme la commande tout de suite.",
                "Merci ! 🙌 Pour commander {product}, envoyez-nous votre nom, votre ville et votre adresse en DM."
            ),
            ar = listOf(
                "اختيار رائع! 📩 راسلنا في الخاص باسمك ومدينتك ورقم هاتفك وسنؤكد طلبك فورا.",
                "شكرا لك! 🙌 لطلب {product} أرسل لنا اسمك وعنوانك في الخاص وسنتكفل بالباقي."
            ),
            darija = listOf(
                "اختيار زوين بزاف! 📩 صيفط لينا الاسم والمدينة ورقم التليفون في الخاص ونأكدو ليك الطلب دابا.",
                "شكرا ليك! 🙌 باش تطلب {product} صيفط لينا الاسم والعنوان ديالك في الخاص وعلينا الباقي."
            )
        ),

        CommentIntent.SHIPPING_QUESTION to bank(
            en = listOf(
                "We deliver all over the country 🚚 Delivery usually takes 24–48 hours depending on your city.",
                "Yes, we ship to your area! 📦 Delivery takes 1–3 working days. Send us your city in DM for the exact fee."
            ),
            fr = listOf(
                "Nous livrons partout au pays 🚚 La livraison prend généralement 24 à 48 heures selon votre ville.",
                "Oui, nous livrons dans votre région ! 📦 Comptez 1 à 3 jours ouvrables. Envoyez votre ville en DM pour le tarif exact."
            ),
            ar = listOf(
                "نوصل لجميع المدن 🚚 يستغرق التوصيل عادة من 24 إلى 48 ساعة حسب مدينتك.",
                "نعم، نوصل إلى منطقتك! 📦 من يوم إلى 3 أيام عمل. أرسل مدينتك في الخاص لمعرفة التكلفة الدقيقة."
            ),
            darija = listOf(
                "كنوصلو لجميع المدن 🚚 التوصيل كياخد غالبا من 24 حتى لـ48 ساعة على حساب المدينة ديالك.",
                "إيه، كنوصلو للمنطقة ديالك! 📦 من نهار حتى لـ3 أيام ديال الخدمة. صيفط المدينة ديالك في الخاص باش تعرف الثمن بالضبط."
            )
        ),

        CommentIntent.AVAILABILITY to bank(
            en = listOf(
                "Yes, {product} is still available ✅ Send us a DM if you'd like to reserve yours.",
                "It's in stock right now 🙌 Would you like me to set one aside for you?"
            ),
            fr = listOf(
                "Oui, {product} est toujours disponible ✅ Envoyez-nous un DM si vous voulez réserver le vôtre.",
                "C'est en stock en ce moment 🙌 Voulez-vous que je vous garde un exemplaire ?"
            ),
            ar = listOf(
                "نعم، {product} ما زال متوفرا ✅ راسلنا في الخاص إذا أردت حجز نسختك.",
                "متوفر حاليا 🙌 هل تريد أن نحجز لك واحدة؟"
            ),
            darija = listOf(
                "إيه، {product} باقي متوفر ✅ صيفط لينا في الخاص إلا بغيتي نحجزو ليك واحد.",
                "كاين دابا في الستوك 🙌 واش بغيتي نحط ليك واحد على جنب؟"
            )
        ),

        CommentIntent.PRODUCT_QUESTION to bank(
            en = listOf(
                "Happy to help! 😊 {product} is one of our best sellers — check the pinned post or our store for photos and full details.",
                "Good question! 🙌 Details, sizes and colors are listed in our store. Anything specific you'd like to know?"
            ),
            fr = listOf(
                "Avec plaisir ! 😊 {product} fait partie de nos meilleures ventes — regardez la publication épinglée ou notre boutique pour les photos et les détails.",
                "Bonne question ! 🙌 Les détails, tailles et couleurs sont dans notre boutique. Quelque chose de précis ?"
            ),
            ar = listOf(
                "بكل سرور! 😊 {product} من أكثر منتجاتنا مبيعا — شاهد المنشور المثبت أو متجرنا للصور والتفاصيل الكاملة.",
                "سؤال جيد! 🙌 التفاصيل والمقاسات والألوان موجودة في متجرنا. هل تريد معرفة شيء محدد؟"
            ),
            darija = listOf(
                "بكل فرح! 😊 {product} من أكثر الحاجات اللي كتباع عندنا — شوف المنشور المثبت ولا المتجر ديالنا للصور والتفاصيل كاملين.",
                "سؤال زوين! 🙌 التفاصيل والمقاسات والألوان كاينين في المتجر ديالنا. واش بغيتي تعرف شي حاجة محددة؟"
            )
        ),

        CommentIntent.COMPLIMENT to bank(
            en = listOf(
                "Thank you so much, you're too kind! ❤️ It means a lot to us.",
                "Wow, thank you! 😍 Comments like yours make our day."
            ),
            fr = listOf(
                "Merci beaucoup, vous êtes très gentil(le) ! ❤️ Ça nous touche énormément.",
                "Wow, merci ! 😍 Ce genre de commentaire illumine notre journée."
            ),
            ar = listOf(
                "شكرا جزيلا، كلامك أسعدنا كثيرا! ❤️ دعمك يعني لنا الكثير.",
                "رائع، شكرا لك! 😍 مثل هذه التعليقات تجعل يومنا أجمل."
            ),
            darija = listOf(
                "شكرا بزاف، كلامك فرحنا بزاف! ❤️ الدعم ديالك كيعني لينا بزاف.",
                "واو، شكرا ليك! 😍 بحال هاد التعليقات كتخلي النهار ديالنا زوين."
            )
        ),

        CommentIntent.GREETING to bank(
            en = listOf(
                "Hello and welcome! 👋 How can we help you today?",
                "Hi there! 😊 Thanks for passing by — looking for anything in particular?"
            ),
            fr = listOf(
                "Bonjour et bienvenue ! 👋 Comment pouvons-nous vous aider aujourd'hui ?",
                "Salut ! 😊 Merci de votre visite — vous cherchez quelque chose en particulier ?"
            ),
            ar = listOf(
                "أهلا وسهلا بك! 👋 كيف يمكننا مساعدتك اليوم؟",
                "أهلا! 😊 شكرا لمرورك — هل تبحث عن شيء محدد؟"
            ),
            darija = listOf(
                "أهلا بيك! 👋 كيفاش نقدرو نعاونوك اليوم؟",
                "سلااام! 😊 شكرا على المرور ديالك — واش كتقلب على شي حاجة محددة؟"
            )
        ),

        CommentIntent.THANKS to bank(
            en = listOf(
                "You're most welcome! ❤️ Thank you for trusting us.",
                "With pleasure! 😊 Don't hesitate to reach out anytime."
            ),
            fr = listOf(
                "Avec grand plaisir ! ❤️ Merci pour votre confiance.",
                "Avec plaisir ! 😊 N'hésitez pas à revenir quand vous voulez."
            ),
            ar = listOf(
                "العفو! ❤️ شكرا على ثقتك بنا.",
                "بكل سرور! 😊 لا تتردد في مراسلتنا في أي وقت."
            ),
            darija = listOf(
                "العفو! ❤️ شكرا على الثقة ديالك فينا.",
                "بكل فرح! 😊 ما تترددش تصيفط لينا في أي وقت."
            )
        ),

        CommentIntent.NEGATIVE to bank(
            en = listOf(
                "I'm really sorry to hear that 🙏 Please send us a DM with your order details so we can fix this for you right away.",
                "Thank you for telling us honestly. That's not the experience we want for you — message us in DM and we'll make it right."
            ),
            fr = listOf(
                "Je suis sincèrement désolé(e) 🙏 Écrivez-nous en DM avec les détails de votre commande pour que nous puissions arranger ça rapidement.",
                "Merci de nous le dire franchement. Ce n'est pas l'expérience que nous voulons pour vous — écrivez-nous en DM et on va régler ça."
            ),
            ar = listOf(
                "أعتذر بشدة عن هذه التجربة 🙏 راسلنا في الخاص بتفاصيل طلبك وسنصلح الأمر فورا.",
                "شكرا لإخبارنا بصراحة. هذه ليست التجربة التي نريدها لك — راسلنا في الخاص وسنصحح كل شيء."
            ),
            darija = listOf(
                "سمح ليا بزاف على هاد التجربة 🙏 صيفط لينا في الخاص تفاصيل الطلب ديالك ونصلحو ليك كلشي دابا.",
                "شكرا على الصراحة ديالك. هادي ماشي التجربة اللي بغينا ليك — صيفط لينا في الخاص ونقادو ليك كلشي."
            )
        ),

        CommentIntent.GENERAL_QUESTION to bank(
            en = listOf(
                "Great question! 😊 Send us a DM with a few more details and we'll answer you right away.",
                "Thanks for asking! 🙌 We're happy to help — could you tell us a bit more in DM?"
            ),
            fr = listOf(
                "Bonne question ! 😊 Envoyez-nous un DM avec un peu plus de détails et on vous répond tout de suite.",
                "Merci pour votre question ! 🙌 Avec plaisir — dites-nous en un peu plus en DM ?"
            ),
            ar = listOf(
                "سؤال جميل! 😊 راسلنا في الخاص ببعض التفاصيل وسنجيبك فورا.",
                "شكرا على سؤالك! 🙌 يسعدنا مساعدتك — هل يمكنك إعطاؤنا مزيدا من المعلومات في الخاص؟"
            ),
            darija = listOf(
                "سؤال زوين! 😊 صيفط لينا في الخاص شوية تفاصيل ونجاوبوك دابا.",
                "شكرا على السؤال ديالك! 🙌 نفرحو نعاونوك — واش تقدر تعطينا شوية معلومات في الخاص؟"
            )
        ),

        CommentIntent.ENGAGEMENT to bank(
            en = listOf(
                "❤️❤️ Thank you for the love! It really keeps us going.",
                "😍 Love your energy! Thanks for being here."
            ),
            fr = listOf(
                "❤️❤️ Merci pour tout cet amour ! Ça nous motive vraiment.",
                "😍 J'adore votre énergie ! Merci d'être là."
            ),
            ar = listOf(
                "❤️❤️ شكرا على هذا الحب! إنه يدعمنا فعلا.",
                "😍 طاقتك رائعة! شكرا لوجودك هنا."
            ),
            darija = listOf(
                "❤️❤️ شكرا على هاد الحب كامل! كيدعمنا بزاف.",
                "😍 الطاقة ديالك زوينة بزاف! شكرا على الحضور ديالك."
            )
        ),

        CommentIntent.OTHER to bank(
            en = listOf(
                "Thanks for your comment! 😊 We read everything — stay tuned for more.",
                "Appreciate you commenting! ❤️ Feel free to ask us anything."
            ),
            fr = listOf(
                "Merci pour votre commentaire ! 😊 On lit tout — à très vite !",
                "Merci de commenter ! ❤️ Posez-nous vos questions librement."
            ),
            ar = listOf(
                "شكرا على تعليقك! 😊 نقرأ كل التعليقات — ترقب المزيد.",
                "نقدر تفاعلك! ❤️ لا تتردد في سؤالنا عن أي شيء."
            ),
            darija = listOf(
                "شكرا على التعليق ديالك! 😊 كنقراو كلشي — تسنى الجديد ديالنا.",
                "كنقدرو التفاعل ديالك! ❤️ سولنا على أي حاجة بغيتي."
            )
        )
    )

    /** Extra sentence appended in DETAILED mode, per intent & language. */
    val details: Map<CommentIntent, Map<SupportedLanguage, String>> = mapOf(
        CommentIntent.PRICE_INQUIRY to mapOf(
            SupportedLanguage.ENGLISH to "The price includes delivery in most cities, and payment is cash on delivery.",
            SupportedLanguage.FRENCH to "Le prix inclut la livraison dans la plupart des villes, et le paiement se fait à la livraison.",
            SupportedLanguage.ARABIC to "السعر يشمل التوصيل في أغلب المدن، والدفع عند الاستلام.",
            SupportedLanguage.DARIJA to "الثمن فيه التوصيل في أغلب المدن، والخلاص عند الاستلام."
        ),
        CommentIntent.ORDER_PURCHASE to mapOf(
            SupportedLanguage.ENGLISH to "We'll confirm availability and the total price with you before shipping anything.",
            SupportedLanguage.FRENCH to "Nous confirmerons la disponibilité et le prix total avec vous avant l'envoi.",
            SupportedLanguage.ARABIC to "سنؤكد التوفر والسعر الإجمالي معك قبل الشحن.",
            SupportedLanguage.DARIJA to "غنأكدو التوفر والثمن الكامل معاك قبل ما نصيفطو أي حاجة."
        ),
        CommentIntent.SHIPPING_QUESTION to mapOf(
            SupportedLanguage.ENGLISH to "You'll receive a tracking update as soon as your parcel leaves us.",
            SupportedLanguage.FRENCH to "Vous recevrez un suivi dès que votre colis partira.",
            SupportedLanguage.ARABIC to "ستصلك حالة التتبع فور مغادرة الطرد لنا.",
            SupportedLanguage.DARIJA to "غادي توصلك حالة التتبع ملي يخرج الكولية من عندنا."
        ),
        CommentIntent.AVAILABILITY to mapOf(
            SupportedLanguage.ENGLISH to "Stock moves fast, so reserving early is the safest way to get yours.",
            SupportedLanguage.FRENCH to "Le stock part vite, réserver tôt est le meilleur moyen de garantir le vôtre.",
            SupportedLanguage.ARABIC to "المخزون ينفد بسرعة، لذا الحجز المبكر هو الطريقة الأسلم.",
            SupportedLanguage.DARIJA to "الستوك كيسالي بسرعة، الحجز بكري هو أضمن طريقة باش تضمن ديالك."
        ),
        CommentIntent.PRODUCT_QUESTION to mapOf(
            SupportedLanguage.ENGLISH to "If you'd like, tell us your size or use case and we'll recommend the best option for you.",
            SupportedLanguage.FRENCH to "Si vous voulez, dites-nous votre taille ou votre besoin et on vous recommandera la meilleure option.",
            SupportedLanguage.ARABIC to "إذا أردت، أخبرنا بمقاسك أو استخدامك وسننصحك بالخيار الأفضل.",
            SupportedLanguage.DARIJA to "إلا بغيتي، قول لينا المقاس ولا الاستعمال ديالك وننصحوك بأحسن اختيار."
        ),
        CommentIntent.COMPLIMENT to mapOf(
            SupportedLanguage.ENGLISH to "We put a lot of care into every piece, and your words prove it's worth it.",
            SupportedLanguage.FRENCH to "Nous mettons beaucoup de soin dans chaque pièce, et vos mots le prouvent.",
            SupportedLanguage.ARABIC to "نضع الكثير من العناية في كل قطعة، وكلماتك تثبت أن الأمر يستحق.",
            SupportedLanguage.DARIJA to "كنحطو بزاف ديال العناية في كل قطعة، وكلامك كيأكد بلي كيستاهل."
        ),
        CommentIntent.GREETING to mapOf(
            SupportedLanguage.ENGLISH to "Take your time browsing — our latest posts and stories have everything new.",
            SupportedLanguage.FRENCH to "Prenez le temps de parcourir — nos dernières publications ont toutes les nouveautés.",
            SupportedLanguage.ARABIC to "خذ وقتك في التصفح — أحدث منشوراتنا وقصصنا فيها كل جديد.",
            SupportedLanguage.DARIJA to "خد وقتك في التصفح — أحدث المنشورات والستوريات ديالنا فيهم كل جديد."
        ),
        CommentIntent.THANKS to mapOf(
            SupportedLanguage.ENGLISH to "Your support helps a small brand like ours grow every day.",
            SupportedLanguage.FRENCH to "Votre soutien aide une petite marque comme la nôtre à grandir chaque jour.",
            SupportedLanguage.ARABIC to "دعمك يساعد علامة صغيرة مثلنا على النمو كل يوم.",
            SupportedLanguage.DARIJA to "الدعم ديالك كيعاون علامة صغيرة بحالنا تكبر كل نهار."
        ),
        CommentIntent.NEGATIVE to mapOf(
            SupportedLanguage.ENGLISH to "Your feedback helps us improve, and we take it seriously.",
            SupportedLanguage.FRENCH to "Votre retour nous aide à nous améliorer, et nous le prenons très au sérieux.",
            SupportedLanguage.ARABIC to "ملاحظاتك تساعدنا على التحسن، ونأخذها على محمل الجد.",
            SupportedLanguage.DARIJA to "الملاحظات ديالك كتعاوننا نتحسنو، وكناخدوها بجدية."
        ),
        CommentIntent.GENERAL_QUESTION to mapOf(
            SupportedLanguage.ENGLISH to "The faster you message us, the faster we can sort it out together.",
            SupportedLanguage.FRENCH to "Plus vite vous nous écrivez, plus vite on règle ça ensemble.",
            SupportedLanguage.ARABIC to "كلما راسلتنا أسرع، أمكننا حل الأمر معا بسرعة أكبر.",
            SupportedLanguage.DARIJA to "كل ما صيفطي لينا بكري، كل ما قدرنا نقادو الأمور بجوج بسرعة كبر."
        ),
        CommentIntent.ENGAGEMENT to mapOf(
            SupportedLanguage.ENGLISH to "Stick around — there's always something new coming for our community.",
            SupportedLanguage.FRENCH to "Restez là — il y a toujours quelque chose de nouveau pour notre communauté.",
            SupportedLanguage.ARABIC to "ابقَ قريبا — هناك دائما جديد لمجتمعنا.",
            SupportedLanguage.DARIJA to "بقى قريب — ديما كاين شي جديد للمجتمع ديالنا."
        ),
        CommentIntent.OTHER to mapOf(
            SupportedLanguage.ENGLISH to "Follow us so you never miss a new drop or a special offer.",
            SupportedLanguage.FRENCH to "Suivez-nous pour ne rien manquer des nouveautés et offres spéciales.",
            SupportedLanguage.ARABIC to "تابعنا حتى لا تفوتك الإصدارات الجديدة والعروض الخاصة.",
            SupportedLanguage.DARIJA to "تبعنا باش ما يفوتك حتى شي جديد ولا عرض خاص."
        )
    )

    fun openers(personality: Personality, language: SupportedLanguage): List<String> = when (language) {
        SupportedLanguage.ENGLISH -> when (personality) {
            Personality.FRIENDLY -> listOf("", "")
            Personality.PROFESSIONAL -> listOf("Thank you for your message. ", "Hello, ")
            Personality.FUNNY -> listOf("Haha, love the energy here 😄 ", "")
            Personality.SALES -> listOf("Great eye! 🙌 ", "Excellent! ✨ ")
        }
        SupportedLanguage.FRENCH -> when (personality) {
            Personality.FRIENDLY -> listOf("", "")
            Personality.PROFESSIONAL -> listOf("Merci pour votre message. ", "Bonjour, ")
            Personality.FUNNY -> listOf("Haha, j'adore l'énergie ici 😄 ", "")
            Personality.SALES -> listOf("Excellent œil ! 🙌 ", "Superbe choix ! ✨ ")
        }
        SupportedLanguage.ARABIC -> when (personality) {
            Personality.FRIENDLY -> listOf("", "")
            Personality.PROFESSIONAL -> listOf("شكرا لرسالتك. ", "أهلا بك، ")
            Personality.FUNNY -> listOf("ههه، طاقة رائعة هنا 😄 ", "")
            Personality.SALES -> listOf("اختيار ممتاز! 🙌 ", "ذوق راقٍ! ✨ ")
        }
        SupportedLanguage.DARIJA -> when (personality) {
            Personality.FRIENDLY -> listOf("", "")
            Personality.PROFESSIONAL -> listOf("شكرا على الرسالة ديالك. ", "أهلا بيك، ")
            Personality.FUNNY -> listOf("هههه، طاقة زوينة هنا 😄 ", "")
            Personality.SALES -> listOf("ذوق عالي بزاف! 🙌 ", "اختيار موفق! ✨ ")
        }
    }

    fun closers(personality: Personality, language: SupportedLanguage): List<String> = when (language) {
        SupportedLanguage.ENGLISH -> when (personality) {
            Personality.FRIENDLY -> listOf("", " Happy to help anytime 💜", "")
            Personality.PROFESSIONAL -> listOf(" Please do not hesitate to contact us.", " We remain at your disposal.")
            Personality.FUNNY -> listOf(" You clearly have great taste 😎", " Comment of the day right there 🏆")
            Personality.SALES -> listOf(" Send us a DM now to reserve yours 📩", " Stock is limited — order today! 🚀")
        }
        SupportedLanguage.FRENCH -> when (personality) {
            Personality.FRIENDLY -> listOf("", " Avec plaisir, toujours 💜", "")
            Personality.PROFESSIONAL -> listOf(" N'hésitez pas à nous contacter.", " Nous restons à votre disposition.")
            Personality.FUNNY -> listOf(" Vous avez clairement du goût 😎", " Commentaire du jour, sans hésiter 🏆")
            Personality.SALES -> listOf(" Envoyez-nous un DM pour réserver le vôtre 📩", " Le stock est limité — commandez aujourd'hui ! 🚀")
        }
        SupportedLanguage.ARABIC -> when (personality) {
            Personality.FRIENDLY -> listOf("", " يسعدنا خدمتك دائما 💜", "")
            Personality.PROFESSIONAL -> listOf(" لا تتردد في التواصل معنا.", " نحن في خدمتك دائما.")
            Personality.FUNNY -> listOf(" ذوقك راقٍ بوضوح 😎", " تعليق اليوم بلا منازع 🏆")
            Personality.SALES -> listOf(" راسلنا الآن في الخاص لحجز نسختك 📩", " المخزون محدود — اطلب اليوم! 🚀")
        }
        SupportedLanguage.DARIJA -> when (personality) {
            Personality.FRIENDLY -> listOf("", " كنفرحو نعاونوك ديما 💜", "")
            Personality.PROFESSIONAL -> listOf(" ما تترددش تتواصل معانا.", " حنا في الخدمة ديالك ديما.")
            Personality.FUNNY -> listOf(" باينة عندك ذوق زوين بزاف 😎", " أحسن تعليق ديال اليوم 🏆")
            Personality.SALES -> listOf(" صيفط لينا دابا في الخاص باش تحجز ديالك 📩", " الستوك محدود — طلب اليوم! 🚀")
        }
    }
}
