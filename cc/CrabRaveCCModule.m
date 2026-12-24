#import <UIKit/UIKit.h>
#import <notify.h>

@interface CCUIToggleModule : NSObject
@property (nonatomic, assign, getter=isSelected) BOOL selected;
- (UIImage *)iconGlyph;
- (UIColor *)selectedColor;
- (void)refreshState;
@end

static NSString *const kCrabDisabledFlag = @"/var/mobile/Library/Preferences/com.giorgio.crabrave.disabled";

@interface CrabRaveCCModule : CCUIToggleModule
@property (nonatomic, assign) int stateToken;
@end

@implementation CrabRaveCCModule

- (instancetype)init {
    self = [super init];
    if (self) {
        __weak typeof(self) weakSelf = self;
        notify_register_dispatch("com.giorgio.crabrave.statechanged", &_stateToken, dispatch_get_main_queue(), ^(int t) {
            [weakSelf refreshState];
        });
    }
    return self;
}

- (void)dealloc {
    if (_stateToken) {
        notify_cancel(_stateToken);
    }
}

- (UIImage *)iconGlyph {
    NSBundle *bundle = [NSBundle bundleForClass:[self class]];
    UIImage *img = [UIImage imageNamed:@"Icon" inBundle:bundle compatibleWithTraitCollection:nil];
    return [img imageWithRenderingMode:UIImageRenderingModeAlwaysTemplate];
}

- (UIColor *)selectedColor {
    return [UIColor colorWithRed:0.94 green:0.27 blue:0.14 alpha:1.0];
}

- (BOOL)isSelected {
    return ![[NSFileManager defaultManager] fileExistsAtPath:kCrabDisabledFlag];
}

- (void)setSelected:(BOOL)selected {
    if (selected) {
        [[NSFileManager defaultManager] removeItemAtPath:kCrabDisabledFlag error:nil];
        notify_post("com.giorgio.crabrave.on");
    } else {
        [@"1" writeToFile:kCrabDisabledFlag atomically:YES encoding:NSUTF8StringEncoding error:nil];
        notify_post("com.giorgio.crabrave.off");
    }
    [super refreshState];
}

@end
