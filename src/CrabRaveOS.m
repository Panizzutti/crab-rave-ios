#import <UIKit/UIKit.h>
#import <AVFoundation/AVFoundation.h>
#import <QuartzCore/QuartzCore.h>
#import <notify.h>

static NSString *const kCrabDisabledFlag = @"/var/mobile/Library/Preferences/com.giorgio.crabrave.disabled";

@interface CrabPassthroughVC : UIViewController
@end

@implementation CrabPassthroughVC
- (BOOL)_canShowWhileLocked { return YES; }
- (BOOL)shouldAutorotate { return NO; }
@end

@interface CrabOverlayWindow : UIWindow
@end

@implementation CrabOverlayWindow
- (BOOL)_canShowWhileLocked { return YES; }
- (BOOL)_canAffectStatusBarAppearance { return NO; }
- (BOOL)_shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)orientation { return NO; }
- (UIView *)hitTest:(CGPoint)point withEvent:(UIEvent *)event { return nil; }
@end

@interface CrabRaveController : NSObject
@property (nonatomic, strong) CrabOverlayWindow *overlayWindow;
@property (nonatomic, strong) UIImageView *crabView;
@property (nonatomic, strong) CADisplayLink *displayLink;
@property (nonatomic, strong) AVAudioPlayer *audioPlayer;
@property (nonatomic, assign) CGFloat posX;
@property (nonatomic, assign) CGFloat posY;
@property (nonatomic, assign) CGFloat velX;
@property (nonatomic, assign) CGFloat velY;
@property (nonatomic, assign) CGFloat crabW;
@property (nonatomic, assign) CGFloat crabH;
@property (nonatomic, assign) CGFloat screenW;
@property (nonatomic, assign) CGFloat screenH;
@property (nonatomic, assign) BOOL active;
@property (nonatomic, assign) BOOL muted;
@property (nonatomic, assign) BOOL controlsRegistered;
@end

@implementation CrabRaveController

+ (instancetype)shared {
    static CrabRaveController *inst = nil;
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{
        inst = [[CrabRaveController alloc] init];
    });
    return inst;
}

- (void)boot {
    [self registerDarwinControls];
    // Zero-resource idle: if disabled on boot/respring, allocate NOTHING at all!
    if ([[NSFileManager defaultManager] fileExistsAtPath:kCrabDisabledFlag]) {
        self.active = NO;
        return;
    }
    [self activateWhenReady];
}

- (UIWindowScene *)findMainWindowScene {
    UIWindowScene *fallback = nil;
    for (UIScene *scene in [UIApplication sharedApplication].connectedScenes) {
        if ([scene isKindOfClass:[UIWindowScene class]]) {
            UIWindowScene *ws = (UIWindowScene *)scene;
            if (ws.screen == [UIScreen mainScreen]) return ws;
            if (!fallback) fallback = ws;
        }
    }
    return fallback;
}

- (void)activateWhenReady {
    @try {
        if ([[NSFileManager defaultManager] fileExistsAtPath:kCrabDisabledFlag]) {
            self.active = NO;
            return;
        }
        UIWindowScene *targetScene = [self findMainWindowScene];
        if (!targetScene) {
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(0.5 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
                [self activateWhenReady];
            });
            return;
        }
        [self buildOverlayWithScene:targetScene];
    } @catch (NSException *e) {
        NSLog(@"[CrabRaveOS] activateWhenReady exception: %@", e);
    }
}

- (void)buildOverlayWithScene:(UIWindowScene *)scene {
    if (self.overlayWindow) return;

    CGRect bounds = [UIScreen mainScreen].bounds;
    self.screenW = bounds.size.width;
    self.screenH = bounds.size.height;
    self.crabW = 112.0;
    self.crabH = 86.0;
    self.posX = (self.screenW - self.crabW) * 0.5;
    self.posY = (self.screenH - self.crabH) * 0.35;
    // Tuned for ultra-lightweight 30 FPS CADisplayLink
    self.velX = 4.6;
    self.velY = 4.1;
    self.active = YES;
    self.muted = NO;

    self.overlayWindow = [[CrabOverlayWindow alloc] initWithWindowScene:scene];
    self.overlayWindow.frame = bounds;
    self.overlayWindow.backgroundColor = [UIColor clearColor];
    self.overlayWindow.opaque = NO;
    self.overlayWindow.userInteractionEnabled = NO;
    self.overlayWindow.windowLevel = UIWindowLevelStatusBar + 999.0;

    CrabPassthroughVC *vc = [[CrabPassthroughVC alloc] init];
    vc.view.backgroundColor = [UIColor clearColor];
    vc.view.opaque = NO;
    vc.view.userInteractionEnabled = NO;
    self.overlayWindow.rootViewController = vc;

    NSMutableArray<UIImage *> *frames = [NSMutableArray arrayWithCapacity:6];
    NSString *assetDir = @"/var/jb/Library/CrabRaveOS";
    for (int i = 0; i < 6; i++) {
        NSString *p = [assetDir stringByAppendingPathComponent:[NSString stringWithFormat:@"crab_%d.png", i]];
        UIImage *img = [UIImage imageWithContentsOfFile:p];
        if (img) [frames addObject:img];
    }

    self.crabView = [[UIImageView alloc] initWithFrame:CGRectMake(self.posX, self.posY, self.crabW, self.crabH)];
    self.crabView.contentMode = UIViewContentModeScaleAspectFit;
    // Pixel-sharp scaling with zero offscreen shadow passes (ultra-low GPU!)
    self.crabView.layer.magnificationFilter = kCAFilterNearest;

    if (frames.count > 0) {
        self.crabView.image = frames.firstObject;
        self.crabView.animationImages = frames;
        self.crabView.animationDuration = 0.48; // 125 BPM beat sync
        self.crabView.animationRepeatCount = 0;
        [self.crabView startAnimating];
    }

    [vc.view addSubview:self.crabView];
    self.overlayWindow.hidden = NO;

    self.displayLink = [CADisplayLink displayLinkWithTarget:self selector:@selector(stepPhysics)];
    // 30 FPS cuts timer wakeups & GPU compositing in half while staying smooth for pixel art
    self.displayLink.preferredFramesPerSecond = 30;
    [self.displayLink addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];

    [self startAudio];
}

- (void)teardownAll {
    // Release EVERYTHING when OFF -> 0% CPU, 0 timers, 0 decoded bitmaps, 0 audio buffers!
    self.active = NO;

    if (self.displayLink) {
        [self.displayLink invalidate];
        self.displayLink = nil;
    }

    if (self.audioPlayer) {
        [self.audioPlayer stop];
        self.audioPlayer = nil;
        @try {
            [[AVAudioSession sharedInstance] setActive:NO
                                           withOptions:AVAudioSessionSetActiveOptionNotifyOthersOnDeactivation
                                                 error:nil];
        } @catch (NSException *e) {}
    }

    if (self.crabView) {
        [self.crabView stopAnimating];
        self.crabView.animationImages = nil;
        self.crabView.image = nil;
        [self.crabView removeFromSuperview];
        self.crabView = nil;
    }

    if (self.overlayWindow) {
        self.overlayWindow.hidden = YES;
        self.overlayWindow.rootViewController = nil;
        self.overlayWindow = nil;
    }
}

- (void)startAudio {
    @try {
        NSString *mp3Path = @"/var/jb/Library/CrabRaveOS/crabrave.mp3";
        if (![[NSFileManager defaultManager] fileExistsAtPath:mp3Path]) return;

        AVAudioSession *session = [AVAudioSession sharedInstance];
        [session setCategory:AVAudioSessionCategoryPlayback
                 withOptions:AVAudioSessionCategoryOptionMixWithOthers
                       error:nil];
        [session setActive:YES error:nil];

        if (!self.audioPlayer) {
            NSURL *url = [NSURL fileURLWithPath:mp3Path];
            self.audioPlayer = [[AVAudioPlayer alloc] initWithContentsOfURL:url error:nil];
            self.audioPlayer.numberOfLoops = -1;
            self.audioPlayer.volume = 0.9;
            [self.audioPlayer prepareToPlay];
        }
        [self.audioPlayer play];
    } @catch (NSException *e) {
        NSLog(@"[CrabRaveOS] Audio exception: %@", e);
    }
}

- (void)setCrabEnabled:(BOOL)enabled {
    if (enabled) {
        [[NSFileManager defaultManager] removeItemAtPath:kCrabDisabledFlag error:nil];
        if (!self.active || !self.overlayWindow) {
            [self activateWhenReady];
        } else if (self.muted) {
            self.muted = NO;
            [self startAudio];
        }
    } else {
        [@"1" writeToFile:kCrabDisabledFlag atomically:YES encoding:NSUTF8StringEncoding error:nil];
        [self teardownAll];
    }
    notify_post("com.giorgio.crabrave.statechanged");
}

- (void)doCornerFlip {
    CABasicAnimation *spin = [CABasicAnimation animationWithKeyPath:@"transform.rotation.z"];
    spin.fromValue = @(0.0);
    spin.toValue = @(M_PI * 2.0);
    spin.duration = 0.55;
    spin.timingFunction = [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionEaseOut];
    [self.crabView.layer addAnimation:spin forKey:@"cornerSpin"];
}

- (void)stepPhysics {
    if (!self.active || !self.crabView) return;

    CGFloat maxX = MAX(10.0, self.screenW - self.crabW);
    CGFloat maxY = MAX(10.0, self.screenH - self.crabH);

    self.posX += self.velX;
    self.posY += self.velY;

    BOOL hitX = NO, hitY = NO;
    if (self.posX <= 0.0) {
        self.posX = 0.0;
        self.velX = fabs(self.velX);
        hitX = YES;
    } else if (self.posX >= maxX) {
        self.posX = maxX;
        self.velX = -fabs(self.velX);
        hitX = YES;
    }

    if (self.posY <= 0.0) {
        self.posY = 0.0;
        self.velY = fabs(self.velY);
        hitY = YES;
    } else if (self.posY >= maxY) {
        self.posY = maxY;
        self.velY = -fabs(self.velY);
        hitY = YES;
    }

    if (hitX || hitY) {
        BOOL nearCornerX = (self.posX <= 14.0 || self.posX >= maxX - 14.0);
        BOOL nearCornerY = (self.posY <= 14.0 || self.posY >= maxY - 14.0);
        if ((hitX && hitY) || (nearCornerX && nearCornerY)) {
            [self doCornerFlip];
        }
    }

    // Update CALayer.position directly with implicit animations disabled (zero UIKit layout cost!)
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    self.crabView.layer.position = CGPointMake(self.posX + self.crabW * 0.5, self.posY + self.crabH * 0.5);
    [CATransaction commit];
}

- (void)registerDarwinControls {
    if (self.controlsRegistered) return;
    self.controlsRegistered = YES;

    int tokToggle = 0, tokOn = 0, tokOff = 0, tokMute = 0, tokCorner = 0;

    notify_register_dispatch("com.giorgio.crabrave.toggle", &tokToggle, dispatch_get_main_queue(), ^(int t) {
        [self setCrabEnabled:!self.active];
    });

    notify_register_dispatch("com.giorgio.crabrave.on", &tokOn, dispatch_get_main_queue(), ^(int t) {
        [self setCrabEnabled:YES];
    });

    notify_register_dispatch("com.giorgio.crabrave.off", &tokOff, dispatch_get_main_queue(), ^(int t) {
        [self setCrabEnabled:NO];
    });

    notify_register_dispatch("com.giorgio.crabrave.mute", &tokMute, dispatch_get_main_queue(), ^(int t) {
        if (!self.active) return;
        self.muted = !self.muted;
        if (self.muted) {
            [self.audioPlayer stop];
            self.audioPlayer = nil;
        } else {
            [self startAudio];
        }
    });

    notify_register_dispatch("com.giorgio.crabrave.corner", &tokCorner, dispatch_get_main_queue(), ^(int t) {
        if (!self.active) return;
        CGFloat maxX = MAX(10.0, self.screenW - self.crabW);
        CGFloat maxY = MAX(10.0, self.screenH - self.crabH);
        CGFloat targetX = (self.velX >= 0) ? maxX : 0.0;
        CGFloat targetY = (self.velY >= 0) ? maxY : 0.0;
        CGFloat dx = targetX - self.posX;
        CGFloat dy = targetY - self.posY;
        CGFloat dist = hypot(dx, dy);
        if (dist > 1.0) {
            CGFloat spd = 6.8;
            self.velX = (dx / dist) * spd;
            self.velY = (dy / dist) * spd;
        }
    });
}

@end

__attribute__((constructor))
static void CrabRaveOSInit(void) {
    @autoreleasepool {
        NSString *bundleID = [[NSBundle mainBundle] bundleIdentifier];
        if (![bundleID isEqualToString:@"com.apple.springboard"]) {
            return;
        }
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(2.0 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
            [[CrabRaveController shared] boot];
        });
    }
}
